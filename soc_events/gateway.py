"""Local-only signed synthetic SOC event intake. Nothing acts on production systems."""

import argparse
from contextlib import contextmanager
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

# Trusted repo-scoped modules; launch with python -I -B.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from adapter import (
    MANIFEST,
    MAX_RESULT,
    ReviewAdapter,
    MissedSignalAdapter,
    ShiftTraceAdapter,
    ExposureLedgerAdapter,
    no_redirect,
)
from store import Store
from dfir_adapter import DfirAdapter

MAX_BODY = 4096
MAX_RESPONSE = MAX_RESULT + 4096
WINDOW = 300
REQUEST_TIMEOUT = 5
MAX_HTTP_THREADS = 8
ID = re.compile(r"[a-f0-9]{32}")
STAMP = re.compile(r"[1-9][0-9]{9,11}")
SIGNATURE = re.compile(r"sha256=[0-9a-f]{64}")


def signed_value(secret, method, path, timestamp, ident, raw):
    prefix = f"{method}\n{path}\n{timestamp}\n{ident}\n".encode("ascii")
    return "sha256=" + hmac.new(secret, prefix + raw, hashlib.sha256).hexdigest()


def strict_json(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError("Duplicate field")
            out[key] = value
        return out

    def invalid(_):
        raise ValueError("Invalid constant")

    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid)


def private_dir(path):
    path = no_redirect(path)
    if not path.is_dir() or (
        os.name != "nt" and (path.stat().st_mode & 0o077 or path.stat().st_uid != os.getuid())
    ):
        raise ValueError("State directory must be private and pre-created")
    return path


def read_secret(path):
    path = no_redirect(path)
    if not path.is_file() or (
        os.name != "nt" and (path.stat().st_mode & 0o077 or path.stat().st_uid != os.getuid())
    ):
        raise ValueError("Secret file must be private")
    with path.open("rb") as f:
        raw = f.read(33)
    if len(raw) != 32:
        raise ValueError("Secret file must contain exactly 32 random bytes")
    return raw


@contextmanager
def state_lock(directory):
    path = directory / "gateway.lock"
    if path.exists() or path.is_symlink():
        no_redirect(path)
        if not path.is_file():
            raise ValueError("Invalid lock file")
    fd = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "r+b") as lock:
        if os.fstat(lock.fileno()).st_size == 0:
            lock.write(b"\0")
            lock.flush()
        lock.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
        # OS releases lock when handle closes, including process death.


class Worker(threading.Thread):
    def __init__(self, store, adapters):
        super().__init__(name="review-worker", daemon=True)
        self.store = store
        self.adapters = adapters
        self.stopping = threading.Event()

    def run(self):
        while not self.stopping.is_set():
            try:
                row = self.store.claim()
            except sqlite3.Error:
                self.stopping.wait(0.2)
                continue
            if row is None:
                self.stopping.wait(0.05)
                continue
            ident, event, fixture, revision, attempts = row
            try:
                if revision != MANIFEST[event]["commit"]:
                    raise ValueError("Pinned revision mismatch")
                result = self.adapters[event].review(fixture)
                self.store.finish(ident, attempts, result)
            except Exception:
                # Never record exception text or raw input. A bounded retry, then terminal failure.
                try:
                    self.store.finish(ident, attempts, None)
                except sqlite3.Error:
                    # A durable running row is recoverable after restart, rather than re-executing ambiguously.
                    self.stopping.set()


class Gateway(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 8
    allow_reuse_address = False

    def __init__(self, port, store, secret):
        self.store = store
        self.secret = secret
        self.slots = threading.BoundedSemaphore(MAX_HTTP_THREADS)
        super().__init__(("127.0.0.1", port), Handler)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        def expire():
            try:
                request.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        timer = threading.Timer(REQUEST_TIMEOUT, expire)
        timer.daemon = True
        timer.start()
        try:
            request.settimeout(REQUEST_TIMEOUT)
            super().process_request_thread(request, address)
        finally:
            timer.cancel()
            self.slots.release()

    def handle_error(self, request, client_address):
        # No traceback or client headers in audit/logs.
        pass


class HTTPError(ValueError):
    def __init__(self, status, code):
        self.status = status
        self.code = code


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    server_version = "SOCEventGateway"
    sys_version = ""

    def log_message(self, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.reply(code, {"error": "invalid-request"})

    def handle_expect_100(self):
        self.reply(417, {"error": "expectation-not-supported"})
        return False

    def reply(self, code, body):
        raw = json.dumps(body, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode()
        if len(raw) > MAX_RESPONSE:
            code, raw = 500, b'{"error":"response-bound"}'
        self.close_connection = True
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        if code == 503:
            self.send_header("Retry-After", "2")
        self.end_headers()
        self.wfile.write(raw)

    def one(self, name, required=True):
        values = self.headers.get_all(name, [])
        if len(values) != 1:
            if not values and not required:
                return None
            raise HTTPError(400, "invalid-header")
        return values[0]

    def preflight(self):
        if (
            self.client_address[0] != "127.0.0.1"
            or self.one("Host") != f"127.0.0.1:{self.server.server_port}"
        ):
            raise HTTPError(403, "local-host-required")
        if any(
            self.headers.get_all(h)
            for h in (
                "Origin",
                "Transfer-Encoding",
                "Content-Encoding",
                "Expect",
                "Forwarded",
                "X-Forwarded-For",
                "X-Forwarded-Host",
            )
        ):
            raise HTTPError(400, "unsupported-header")

    def envelope(self, raw):
        try:
            timestamp = self.one("X-SOC-Timestamp")
            ident = self.one("X-SOC-Delivery-ID")
            signature = self.one("X-SOC-Signature")
        except HTTPError:
            raise HTTPError(401, "authentication-failed") from None
        if not (STAMP.fullmatch(timestamp) and ID.fullmatch(ident) and SIGNATURE.fullmatch(signature)):
            raise HTTPError(401, "authentication-failed")
        if abs(int(time.time()) - int(timestamp)) > WINDOW:
            raise HTTPError(401, "authentication-failed")
        expected = signed_value(self.server.secret, self.command, self.path, timestamp, ident, raw)
        if not hmac.compare_digest(expected, signature):
            raise HTTPError(401, "authentication-failed")
        return ident

    def do_POST(self):
        try:
            self.preflight()
            if self.path != "/events":
                raise HTTPError(404, "not-found")
            if self.one("Content-Type") != "application/json":
                raise HTTPError(415, "json-required")
            length = self.one("Content-Length")
            if not re.fullmatch(r"[1-9][0-9]{0,7}", length):
                raise HTTPError(400, "invalid-length")
            if int(length) > MAX_BODY:
                raise HTTPError(413, "body-bound")
            raw = self.rfile.read(int(length))
            if len(raw) != int(length):
                raise HTTPError(400, "incomplete-body")
            ident = self.envelope(raw)
            try:
                data = strict_json(raw)
            except (ValueError, UnicodeError, RecursionError):
                raise HTTPError(400, "invalid-json") from None
            if (
                not isinstance(data, dict)
                or set(data) != {"version", "event", "fixture"}
                or type(data["version"]) is not int
                or data["version"] != 1
            ):
                raise HTTPError(400, "invalid-event")
            event, fixture = data["event"], data["fixture"]
            if (
                not isinstance(event, str)
                or not isinstance(fixture, str)
                or event not in MANIFEST
                or fixture not in MANIFEST[event]["ids"]
            ):
                raise HTTPError(400, "invalid-event")
            outcome, state = self.server.store.accept(
                ident, hashlib.sha256(raw).hexdigest(), event, fixture, MANIFEST[event]["commit"]
            )
            if outcome == "conflict":
                raise HTTPError(409, "delivery-conflict")
            if outcome == "full":
                raise HTTPError(503, "queue-full")
            self.reply(
                202,
                {
                    "delivery_id": ident,
                    "state": state,
                    "duplicate": outcome == "duplicate",
                    "synthetic_only": True,
                    "operational_approval": False,
                },
            )
        except HTTPError as exc:
            self.reply(exc.status, {"error": exc.code})
        except sqlite3.Error:
            self.reply(503, {"error": "store-unavailable"})
        except (OSError, TimeoutError):
            self.close_connection = True

    def do_GET(self):
        try:
            self.preflight()
            match = re.fullmatch(r"/events/([a-f0-9]{32})", self.path)
            if match is None:
                raise HTTPError(404, "not-found")
            if self.one("Content-Length", required=False) not in (None, "0"):
                raise HTTPError(400, "unexpected-body")
            ident = self.envelope(b"")
            if ident != match[1]:
                raise HTTPError(401, "authentication-failed")
            result = self.server.store.status(ident)
            if result is None:
                raise HTTPError(404, "not-found")
            self.reply(202 if result["state"] in ("pending", "running") else 200, result)
        except HTTPError as exc:
            self.reply(exc.status, {"error": exc.code})
        except sqlite3.Error:
            self.reply(503, {"error": "store-unavailable"})
        except (OSError, TimeoutError):
            self.close_connection = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--closurelens", required=True, help="Pinned absolute standalone Review Engine checkout"
    )
    parser.add_argument(
        "--missedsignal", required=True, help="Pinned absolute standalone MissedSignal checkout"
    )
    parser.add_argument(
        "--shifttrace", required=True, help="Pinned absolute standalone ShiftTrace checkout"
    )
    parser.add_argument(
        "--exposureledger", required=True, help="Pinned absolute standalone ExposureLedger checkout"
    )
    parser.add_argument(
        "--dfir", required=True, help="Pinned absolute standalone DFIR checkout with release build"
    )
    parser.add_argument("--dfir-sha256", required=True, help="SHA-256 of the operator-trusted built CLI")
    parser.add_argument("--state-dir", required=True, help="Pre-created private absolute local directory")
    parser.add_argument("--secret-file", required=True, help="Private file containing 32 random bytes")
    parser.add_argument("--port", type=int, default=8780)
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Invalid port")
    # Keep only process essentials and operator Git PATH. Never inherit credentials or model env.
    for key in tuple(os.environ):
        if key.upper() not in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH"}:
            del os.environ[key]
    try:
        directory = private_dir(args.state_dir)
        secret = read_secret(args.secret_file)
        with state_lock(directory), tempfile.TemporaryDirectory(prefix="soc-events-") as tmp:
            # A private state directory prevents untrusted local file replacement; never follow existing redirects.
            for name in (
                "events.sqlite3",
                "events.sqlite3-journal",
                "events.sqlite3-wal",
                "events.sqlite3-shm",
            ):
                p = directory / name
                if p.exists() or p.is_symlink():
                    no_redirect(p)
                    if not p.is_file():
                        raise ValueError("Invalid state file")
            adapters = {
                "closurelens.review": ReviewAdapter(args.closurelens, tmp),
                "missedsignal.replay": MissedSignalAdapter(args.missedsignal, tmp),
                "shifttrace.handover": ShiftTraceAdapter(args.shifttrace, tmp),
                "exposureledger.review": ExposureLedgerAdapter(args.exposureledger, tmp),
                "dfir.review": DfirAdapter(args.dfir, args.dfir_sha256, tmp),
            }
            store = Store(directory / "events.sqlite3")
            with Gateway(args.port, store, secret) as server:
                worker = Worker(store, adapters)
                worker.start()
                print(f"READY 127.0.0.1:{server.server_port}", flush=True)
                try:
                    server.serve_forever(poll_interval=0.1)
                except KeyboardInterrupt:
                    pass
                finally:
                    worker.stopping.set()
                    worker.join(timeout=17)
    except (ValueError, OSError, sqlite3.Error, subprocess.SubprocessError):
        parser.exit(
            2,
            "Gateway startup failed: verify private paths, pinned engine and exclusive state directory.\n",
        )


if __name__ == "__main__":
    main()
