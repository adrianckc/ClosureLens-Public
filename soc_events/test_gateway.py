"""Actual loopback HTTP, persistent idempotence, worker, and pinned engine parity."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, closing
import hashlib
import http.client
import json
import os
from pathlib import Path
import queue
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from adapter import (
    MANIFEST,
    ReviewAdapter,
    MissedSignalAdapter,
    ShiftTraceAdapter,
    ExposureLedgerAdapter,
    clean_env,
    verified_bytes,
)
from gateway import Gateway, Worker, signed_value, state_lock, MAX_BODY, REQUEST_TIMEOUT
from store import Store
from dfir_adapter import DfirAdapter, command, MAX_STDOUT
from file_security import private_mkdir

HERE = Path(__file__).resolve().parent
CHECKOUT = Path(os.environ["SOC_EVENTS_CLOSURELENS_CHECKOUT"])
MISSED_CHECKOUT = Path(os.environ["SOC_EVENTS_MISSEDSIGNAL_CHECKOUT"])
SHIFT_CHECKOUT = Path(os.environ["SOC_EVENTS_SHIFTTRACE_CHECKOUT"])
EXPOSURE_CHECKOUT = Path(os.environ["SOC_EVENTS_EXPOSURELEDGER_CHECKOUT"])
DFIR_CHECKOUT = Path(os.environ["SOC_EVENTS_DFIR_CHECKOUT"])
DFIR_BINARY = DFIR_CHECKOUT / "target" / "release" / ("dfir-lab.exe" if os.name == "nt" else "dfir-lab")
DFIR_SHA256 = os.environ["SOC_EVENTS_DFIR_SHA256"]
DFIR = "dfir.review"
EXPOSURE = "exposureledger.review"
SHIFT = "shifttrace.handover"
MISSED = "missedsignal.replay"
EVENT = "closurelens.review"
REVISION = MANIFEST[EVENT]["commit"]
DEMOS = MANIFEST[EVENT]["ids"]


def payload(fixture="late-evidence", event=EVENT):
    return json.dumps({"version": 1, "event": event, "fixture": fixture}, separators=(",", ":")).encode()


def request(
    port,
    secret,
    ident,
    body=None,
    *,
    method="POST",
    path="/events",
    timestamp=None,
    overrides=None,
    signature_body=None,
):
    stamp = str(int(time.time()) if timestamp is None else timestamp)
    raw = body if body is not None else b""
    headers = {
        "Host": f"127.0.0.1:{port}",
        "X-SOC-Timestamp": stamp,
        "X-SOC-Delivery-ID": ident,
        "X-SOC-Signature": signed_value(
            secret, method, path, stamp, ident, raw if signature_body is None else signature_body
        ),
    }
    if method == "POST":
        headers.update({"Content-Type": "application/json", "Content-Length": str(len(raw))})
    for key, value in (overrides or {}).items():
        if value is None:
            headers.pop(key, None)
        else:
            headers[key] = value
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=8)
    try:
        conn.request(method, path, body=raw if method == "POST" else None, headers=headers)
        resp = conn.getresponse()
        raw = resp.read(300000)
        return resp.status, json.loads(raw), dict(resp.getheaders())
    finally:
        conn.close()


def status(port, secret, ident):
    return request(port, secret, ident, method="GET", path="/events/" + ident)


def wait_terminal(port, secret, ident, limit=25):
    deadline = time.monotonic() + limit
    while time.monotonic() < deadline:
        code, data, _ = status(port, secret, ident)
        if data.get("state") in ("completed", "failed"):
            return data
        if code != 202:
            raise AssertionError((code, data))
        time.sleep(0.05)
    raise AssertionError("Job did not reach terminal state")


@contextmanager
def server_only(store, secret):
    server = Gateway(0, store, secret)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        thread.join(5)
        server.server_close()


class GatewayTests(unittest.TestCase):
    def setUp(self):
        parent = Path(os.environ.get("SOC_EVENTS_TEST_ROOT", tempfile.gettempdir())).resolve()
        self.root = parent / ("soc-events-test-" + secrets.token_hex(12))
        private_mkdir(self.root)
        self.addCleanup(shutil.rmtree, self.root)
        self.secret = secrets.token_bytes(32)
        self.secret_path = self.root / "secret"
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
        with os.fdopen(os.open(self.secret_path, flags, 0o600), "wb") as stream:
            stream.write(self.secret)
        self.state = self.root / "state"
        private_mkdir(self.state)

    @contextmanager
    def real_process(self):
        p = subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-B",
                str(HERE / "gateway.py"),
                "--closurelens",
                str(CHECKOUT),
                "--missedsignal",
                str(MISSED_CHECKOUT),
                "--shifttrace",
                str(SHIFT_CHECKOUT),
                "--exposureledger",
                str(EXPOSURE_CHECKOUT),
                "--dfir",
                str(DFIR_CHECKOUT),
                "--dfir-sha256",
                DFIR_SHA256,
                "--state-dir",
                str(self.state),
                "--secret-file",
                str(self.secret_path),
                "--port",
                "0",
            ],
            env={**clean_env(), "PATH": os.environ["PATH"], "SOC_LOCAL_MODEL": "fake-not-real"},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=HERE,
        )
        try:
            lines = queue.Queue()
            t = threading.Thread(target=lambda: lines.put(p.stdout.readline()), daemon=True)
            t.start()
            line = lines.get(timeout=20)
            if not line.startswith(b"READY 127.0.0.1:"):
                raise AssertionError("Gateway did not start")
            yield int(line.split(b":")[-1])
        finally:
            p.terminate()
            p.wait(timeout=8)
            p.stdout.close()
            p.stderr.close()

    def test_real_entrypoint_all_six_parity_and_persistent_replay(self):
        ids = {}
        with self.real_process() as port:
            for fixture in DEMOS:
                ident = secrets.token_hex(16)
                ids[fixture] = ident
                code, accept, headers = request(port, self.secret, ident, payload(fixture))
                self.assertEqual(code, 202)
                self.assertFalse(accept["duplicate"])
                self.assertFalse(accept["operational_approval"])
                self.assertEqual(headers["Cache-Control"], "no-store")
                done = wait_terminal(port, self.secret, ident)
                self.assertEqual(done["state"], "completed")
                self.assertEqual(done["attempts"], 1)
                self.assertEqual(done["revision"], REVISION)
                reference = subprocess.check_output(
                    [
                        sys.executable,
                        "-I",
                        "-B",
                        "-c",
                        "import sys,json;sys.path.insert(0,sys.argv[1]);from closurelens_review import analyze;print(json.dumps(analyze(json.load(open(sys.argv[2],encoding='utf-8'))[sys.argv[3]]),ensure_ascii=True))",
                        str(CHECKOUT),
                        str(CHECKOUT / "closurelens_review/mcp_cases.json"),
                        fixture,
                    ],
                    env=clean_env(),
                    timeout=15,
                )
                self.assertEqual(done["result"], json.loads(reference))
                self.assertFalse(done["operational_approval"])
        # Gateway restart keeps IDs and complete result; same delivery cannot enqueue again.
        with self.real_process() as port:
            ident = ids["late-evidence"]
            code, replay, _ = request(port, self.secret, ident, payload())
            self.assertEqual(code, 202)
            self.assertTrue(replay["duplicate"])
            self.assertEqual(status(port, self.secret, ident)[1]["attempts"], 1)
            self.assertEqual(
                request(port, self.secret, ident, payload(), timestamp=int(time.time()) - 301)[0], 401
            )
            self.assertEqual(
                request(port, self.secret, secrets.token_hex(16), method="GET", path="/events/" + ident)[0],
                401,
            )
            self.assertEqual(request(port, self.secret, ident, payload("phishing"))[0], 409)
            with closing(sqlite3.connect(self.state / "events.sqlite3")) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM deliveries").fetchone()[0], 6)
                self.assertEqual(db.execute("SELECT count(*) FROM audit").fetchone()[0], 18)
                self.assertNotIn(self.secret.hex(), str(db.execute("SELECT * FROM audit").fetchall()))

    def test_missedsignal_all_17_actual_http_parity(self):
        spec = MANIFEST[MISSED]
        ids = {}
        with self.real_process() as port:
            for fixture, relative in spec["fixture_files"].items():
                ident = secrets.token_hex(16)
                ids[fixture] = ident
                code, accept, _ = request(port, self.secret, ident, payload(fixture, MISSED))
                self.assertEqual(code, 202)
                self.assertFalse(accept["duplicate"])
                done = wait_terminal(port, self.secret, ident)
                self.assertEqual(done["state"], "completed")
                self.assertEqual(done["revision"], spec["commit"])
                self.assertEqual(done["attempts"], 1)
                self.assertFalse(done["operational_approval"])
                reference = subprocess.check_output(
                    [
                        sys.executable,
                        "-I",
                        "-B",
                        "-c",
                        "import sys,json;sys.path.insert(0,sys.argv[1]);from engine import analyze;print(json.dumps(analyze(json.load(open(sys.argv[2],encoding='utf-8'))),ensure_ascii=True))",
                        str(MISSED_CHECKOUT),
                        str(MISSED_CHECKOUT / relative),
                    ],
                    env=clean_env(),
                    timeout=15,
                )
                actual = done["result"]
                self.assertEqual(actual, json.loads(reference))
                self.assertEqual(actual["release"], "1.0.2")
                self.assertLessEqual(
                    len(json.dumps(actual, ensure_ascii=True, separators=(",", ":")).encode()), 32768
                )
                self.assertTrue(
                    all(r["observed_alerts"] is None and r["ticket"] is None for r in actual["trial"])
                )
                if fixture == "late-arrival":
                    self.assertEqual(
                        actual["metrics"], {"Events": 2, "Runs": 3, "Late runs": 1, "Trial matches": 1}
                    )
                    self.assertEqual([r["observed_alerts"] for r in actual["runs"]], [0, 0, 0])
                    self.assertEqual(
                        [r["prediction"] for r in actual["trial"]],
                        ["LATE_ARRIVAL", "MATCH", "BELOW_THRESHOLD"],
                    )
                    self.assertEqual(actual["trial"][1]["matched"], ["EV-01"])
                if fixture == "shared-dependency":
                    self.assertTrue(actual["related_replays"])
            latest = ids["late-arrival"]
            self.assertEqual(request(port, self.secret, latest, payload("late-evidence", EVENT))[0], 409)
            for key, event in (
                ("late-evidence", MISSED),
                ("late-arrival", EVENT),
                ("../private.json", MISSED),
                ("https://example.invalid", MISSED),
            ):
                self.assertEqual(
                    request(port, self.secret, secrets.token_hex(16), payload(key, event))[0], 400
                )
        with self.real_process() as port:
            ident = ids["late-arrival"]
            code, reply, _ = request(port, self.secret, ident, payload("late-arrival", MISSED))
            self.assertEqual(code, 202)
            self.assertTrue(reply["duplicate"])
            self.assertEqual(status(port, self.secret, ident)[1]["attempts"], 1)
            with closing(sqlite3.connect(self.state / "events.sqlite3")) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM deliveries").fetchone()[0], 17)
                self.assertEqual(db.execute("SELECT count(*) FROM audit").fetchone()[0], 51)

    def test_missedsignal_source_fixture_pins_and_result_bound(self):
        with tempfile.TemporaryDirectory(dir=self.root) as temp:
            adapter = MissedSignalAdapter(MISSED_CHECKOUT, temp)
            self.assertEqual(len(adapter.cases), 17)
            self.assertFalse((adapter.snapshot / "app.py").exists())
            self.assertFalse((adapter.snapshot / "mcp_server.py").exists())
            self.assertFalse((adapter.snapshot / "experiments").exists())
            spec = MANIFEST[MISSED]
            relative = spec["fixture_files"]["late-arrival"]
            p = Path(temp).resolve() / relative
            p.parent.mkdir()
            p.write_bytes((MISSED_CHECKOUT / relative).read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "integrity"):
                verified_bytes(Path(temp).resolve(), relative, spec["sha256"][relative])
            # Private test snapshot only; actual engine and checkout remain intact.
            module = adapter.snapshot / "engine.py"
            module.write_text(
                "def analyze(payload):\n    return {'oversize':'x'*33000}\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "bound"):
                adapter.review("late-arrival")

    def test_shifttrace_all_four_actual_http_parity_and_handover_invariants(self):
        spec = MANIFEST[SHIFT]
        expected = {
            "lost-context": ((3, 2, 2, 3), "closed", True, "Mint", False),
            "ownership-gap": ((3, 2, 2, 1), "investigating", True, None, False),
            "verified-close": ((0, 0, 0, 2), "closed", False, "Slate", True),
            "review-intake": ((0, 0, 0, 0), "investigating", False, "Blue", False),
        }
        ids = {}
        with self.real_process() as port:
            for fixture, relative in spec["fixture_files"].items():
                ident = secrets.token_hex(16)
                ids[fixture] = ident
                code, accept, _ = request(port, self.secret, ident, payload(fixture, SHIFT))
                self.assertEqual(code, 202)
                self.assertFalse(accept["duplicate"])
                self.assertFalse(accept["operational_approval"])
                done = wait_terminal(port, self.secret, ident)
                self.assertEqual(done["state"], "completed")
                self.assertEqual(done["revision"], spec["commit"])
                self.assertEqual(done["attempts"], 1)
                self.assertFalse(done["operational_approval"])
                self.assertTrue(done["synthetic_only"])
                reference = subprocess.check_output(
                    [
                        sys.executable,
                        "-I",
                        "-B",
                        "-c",
                        "import sys,json;sys.path.insert(0,sys.argv[1]);from engine import analyze;print(json.dumps(analyze(json.load(open(sys.argv[2],encoding='utf-8'))),ensure_ascii=True))",
                        str(SHIFT_CHECKOUT),
                        str(SHIFT_CHECKOUT / relative),
                    ],
                    env=clean_env(),
                    timeout=15,
                )
                actual = done["result"]
                self.assertEqual(actual, json.loads(reference))
                self.assertEqual(actual["release"], "1.0.0")
                self.assertLessEqual(
                    len(json.dumps(actual, ensure_ascii=True, separators=(",", ":")).encode()), 8192
                )
                metrics, state, hold, owner, supported = expected[fixture]
                self.assertEqual(
                    actual["metrics"], dict(zip(("Open", "Missing now", "Overdue", "Transfers"), metrics))
                )
                self.assertEqual(actual["timeline"][-1]["state"], state)
                self.assertEqual(actual["timeline"][-1]["decision_supported"], supported)
                self.assertEqual(actual["hold"], hold)
                self.assertEqual(actual["draft"]["owner_to_confirm"], owner)
                self.assertFalse(actual["draft"]["acknowledged"])
                self.assertEqual(
                    actual["draft"]["as_of"],
                    "2026-12-01T12:00:00+00:00"
                    if fixture == "review-intake"
                    else "2026-12-02T13:00:00+00:00",
                )
                if fixture in ("lost-context", "ownership-gap"):
                    self.assertEqual(
                        [(r["id"], r["due"], r["refs"], r["overdue"]) for r in actual["draft"]["work"]],
                        [
                            ("A1", "2026-12-01T22:00:00+00:00", ["E1"], True),
                            ("H1", "2026-12-02T04:00:00+00:00", ["E1"], True),
                            ("A3", "2026-12-02T16:00:00+00:00", ["E4"], False),
                        ],
                    )
                    self.assertEqual(actual["timeline"][-1]["rejected"], ["A3"])
                if fixture == "ownership-gap":
                    self.assertIn({"code": "UNKNOWN_REF", "subject": "X1"}, actual["draft"]["verify"])
                    self.assertIn({"code": "NOT_AVAILABLE", "subject": "E5"}, actual["draft"]["verify"])
            same = ids["lost-context"]
            self.assertEqual(request(port, self.secret, same, payload("late-evidence", EVENT))[0], 409)
            self.assertEqual(request(port, self.secret, same, payload("late-arrival", MISSED))[0], 409)
            for key, event in (
                ("late-evidence", SHIFT),
                ("late-arrival", SHIFT),
                ("lost-context", EVENT),
                ("lost-context", MISSED),
                ("../private.json", SHIFT),
                ("https://example.invalid", SHIFT),
            ):
                self.assertEqual(
                    request(port, self.secret, secrets.token_hex(16), payload(key, event))[0], 400
                )
            bad_body = json.dumps(
                {"version": 1, "event": SHIFT, "fixture": "lost-context", "ticket": "not-a-supported-input"}
            ).encode()
            self.assertEqual(request(port, self.secret, secrets.token_hex(16), bad_body)[0], 400)
        with self.real_process() as port:
            ident = ids["lost-context"]
            reply = request(port, self.secret, ident, payload("lost-context", SHIFT))
            self.assertEqual(reply[0], 202)
            self.assertTrue(reply[1]["duplicate"])
            self.assertEqual(status(port, self.secret, ident)[1]["attempts"], 1)
            with closing(sqlite3.connect(self.state / "events.sqlite3")) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM deliveries").fetchone()[0], 4)
                self.assertEqual(db.execute("SELECT count(*) FROM audit").fetchone()[0], 12)

    def test_shifttrace_source_fixture_pins_and_result_bound(self):
        with tempfile.TemporaryDirectory(dir=self.root) as temp:
            adapter = ShiftTraceAdapter(SHIFT_CHECKOUT, temp)
            self.assertEqual(
                list(adapter.cases), ["lost-context", "ownership-gap", "verified-close", "review-intake"]
            )
            self.assertEqual(
                sorted(p.name for p in adapter.snapshot.iterdir()),
                ["adapters.py", "engine.py", "formats.py", "scope.py"],
            )
            spec = MANIFEST[SHIFT]
            relative = spec["fixture_files"]["lost-context"]
            p = Path(temp).resolve() / relative
            p.parent.mkdir()
            p.write_bytes((SHIFT_CHECKOUT / relative).read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "integrity"):
                verified_bytes(Path(temp).resolve(), relative, spec["sha256"][relative])
            module = adapter.snapshot / "engine.py"
            module.write_text("def analyze(payload):\n    return {'oversize':'x'*9000}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "bound"):
                adapter.review("lost-context")

    def test_exposureledger_all_four_actual_http_parity_and_trace_invariants(self):
        spec = MANIFEST[EXPOSURE]
        expected = {
            "finance-mailbox": (2, 2, 2, 2, 1, 3, True),
            "conflicting-traces": (1, 1, 2, 4, 1, 3, True),
            "internal-actions": (0, 0, 0, 0, 8, 4, True),
            "partial-history": (2, 0, 0, 10, 0, 0, False),
        }
        ids = {}
        with self.real_process() as port:
            for fixture, relative in spec["fixture_files"].items():
                ident = secrets.token_hex(16)
                ids[fixture] = ident
                code, accept, _ = request(port, self.secret, ident, payload(fixture, EXPOSURE))
                self.assertEqual(code, 202)
                self.assertFalse(accept["duplicate"])
                self.assertFalse(accept["operational_approval"])
                done = wait_terminal(port, self.secret, ident)
                self.assertEqual(done["state"], "completed")
                self.assertEqual(done["revision"], spec["commit"])
                self.assertEqual(done["attempts"], 1)
                self.assertTrue(done["synthetic_only"])
                self.assertFalse(done["operational_approval"])
                reference = subprocess.check_output(
                    [
                        sys.executable,
                        "-I",
                        "-B",
                        "-c",
                        "import sys,json;sys.path.insert(0,sys.argv[1]);from engine import analyze;print(json.dumps(analyze(json.load(open(sys.argv[2],encoding='utf-8'))),ensure_ascii=True))",
                        str(EXPOSURE_CHECKOUT),
                        str(EXPOSURE_CHECKOUT / relative),
                    ],
                    env=clean_env(),
                    timeout=15,
                )
                actual = done["result"]
                self.assertEqual(actual, json.loads(reference))
                self.assertEqual(actual["release"], "1.0.1")
                self.assertLessEqual(
                    len(json.dumps(actual, ensure_ascii=True, separators=(",", ":")).encode()), 8192
                )
                values = expected[fixture]
                self.assertEqual(
                    actual["counts"],
                    dict(
                        zip(
                            ("confirmed", "potential", "blocked", "unknown", "local", "outside"), values[:6]
                        )
                    ),
                )
                self.assertEqual(
                    actual["metrics"],
                    dict(zip(("Confirmed", "Potential", "Blocked", "Unknown"), values[:4])),
                )
                self.assertEqual(actual["history_complete"], values[-1])
                self.assertEqual(sum(actual["counts"].values()), 12)
                rows = {r["id"]: r for r in actual["ledger"]}
                if fixture in ("finance-mailbox", "conflicting-traces", "partial-history"):
                    route = rows["M02"]["routes"]
                    self.assertEqual(
                        route,
                        [
                            {
                                "rule": "R1",
                                "revision": "V1",
                                "action": "forward",
                                "external": True,
                                "matched": True,
                                "outcome": "unknown" if fixture == "conflicting-traces" else "confirmed",
                                "reason": "conflicting_trace"
                                if fixture == "conflicting-traces"
                                else "delivery_trace",
                                "traces": ["T01", "T06"] if fixture == "conflicting-traces" else ["T01"],
                            }
                        ],
                    )
                    self.assertEqual(rows["M02"]["time"], "2026-12-01T09:42:00+00:00")
                    self.assertEqual(actual["windows"][-1]["end"], "2026-12-01T14:18:00+00:00")
                if fixture == "finance-mailbox":
                    self.assertEqual(rows["M12"]["outcome"], "outside")
                if fixture == "internal-actions":
                    self.assertTrue(
                        all(not route["external"] for row in rows.values() for route in row["routes"])
                    )
                if fixture == "partial-history":
                    self.assertEqual(rows["M01"]["outcome"], "unknown")
            same = ids["finance-mailbox"]
            for fixture, event in (
                ("late-evidence", EVENT),
                ("late-arrival", MISSED),
                ("lost-context", SHIFT),
            ):
                self.assertEqual(request(port, self.secret, same, payload(fixture, event))[0], 409)
                self.assertEqual(
                    request(port, self.secret, secrets.token_hex(16), payload(fixture, EXPOSURE))[0], 400
                )
                self.assertEqual(
                    request(port, self.secret, secrets.token_hex(16), payload("finance-mailbox", event))[0],
                    400,
                )
            for key in ("../private.json", "https://example.invalid", "unknown"):
                self.assertEqual(
                    request(port, self.secret, secrets.token_hex(16), payload(key, EXPOSURE))[0], 400
                )
            bad_body = json.dumps(
                {
                    "version": 1,
                    "event": EXPOSURE,
                    "fixture": "finance-mailbox",
                    "mailbox": "not-a-supported-input",
                }
            ).encode()
            self.assertEqual(request(port, self.secret, secrets.token_hex(16), bad_body)[0], 400)
        with self.real_process() as port:
            ident = ids["finance-mailbox"]
            reply = request(port, self.secret, ident, payload("finance-mailbox", EXPOSURE))
            self.assertEqual(reply[0], 202)
            self.assertTrue(reply[1]["duplicate"])
            self.assertEqual(status(port, self.secret, ident)[1]["attempts"], 1)
            with closing(sqlite3.connect(self.state / "events.sqlite3")) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM deliveries").fetchone()[0], 4)
                self.assertEqual(db.execute("SELECT count(*) FROM audit").fetchone()[0], 12)

    def test_exposureledger_source_fixture_pins_and_result_bound(self):
        with tempfile.TemporaryDirectory(dir=self.root) as temp:
            adapter = ExposureLedgerAdapter(EXPOSURE_CHECKOUT, temp)
            self.assertEqual(
                list(adapter.cases),
                ["finance-mailbox", "conflicting-traces", "internal-actions", "partial-history"],
            )
            self.assertEqual(
                sorted(p.name for p in adapter.snapshot.iterdir()),
                ["adapters.py", "engine.py", "formats.py", "scope.py"],
            )
            spec = MANIFEST[EXPOSURE]
            relative = spec["fixture_files"]["finance-mailbox"]
            p = Path(temp).resolve() / relative
            p.parent.mkdir()
            p.write_bytes((EXPOSURE_CHECKOUT / relative).read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "integrity"):
                verified_bytes(Path(temp).resolve(), relative, spec["sha256"][relative])
            module = adapter.snapshot / "engine.py"
            module.write_text("def analyze(payload):\n    return {'oversize':'x'*9000}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "bound"):
                adapter.review("finance-mailbox")

    def test_dfir_all_three_actual_http_full_report_and_receipt_parity(self):
        spec = MANIFEST[DFIR]
        hashes = {record["path"]: record["sha256"] for record in spec["integrity"]}
        # Independent original CLI invocations; fixed cases and parameters from upstream docs.
        trials = {
            "journal": ("fixtures/v3-journal.jsonl", (), (8, 6, 2, 2)),
            "auth": (
                "fixtures/v3-auth.txt",
                ("--year", "2025", "--offset", "+08:00", "--boot", "lab-boot"),
                (7, 5, 0, 2),
            ),
            "audit": ("fixtures/v3-audit.txt", ("--boot", "lab-boot"), (10, 8, 1, 2)),
        }
        self.assertEqual(hashlib.sha256(DFIR_BINARY.read_bytes()).hexdigest(), DFIR_SHA256)
        ids = {}
        with self.real_process() as port:
            for fixture, (relative, options, counts) in trials.items():
                ident = secrets.token_hex(16)
                ids[fixture] = ident
                code, accept, _ = request(port, self.secret, ident, payload(fixture, DFIR))
                self.assertEqual(code, 202)
                self.assertFalse(accept["operational_approval"])
                done = wait_terminal(port, self.secret, ident, limit=40)
                self.assertEqual(done["state"], "completed")
                self.assertEqual(done["revision"], spec["commit"])
                self.assertEqual(done["attempts"], 1)
                self.assertTrue(done["synthetic_only"])
                self.assertFalse(done["operational_approval"])
                actual = done["result"]
                with tempfile.TemporaryDirectory(dir=self.root) as directory:
                    tmp = Path(directory)
                    case, receipt = tmp / "case", tmp / "receipt.sha256"
                    subprocess.run(
                        [
                            str(DFIR_BINARY),
                            "analyze",
                            str(case),
                            fixture,
                            str(DFIR_CHECKOUT / relative),
                            *options,
                            "--receipt",
                            str(receipt),
                        ],
                        cwd=tmp,
                        env=clean_env(),
                        check=True,
                        timeout=15,
                        capture_output=True,
                    )
                    verification = subprocess.check_output(
                        [str(DFIR_BINARY), "verify-v3", str(case), "--receipt", str(receipt)],
                        cwd=tmp,
                        env=clean_env(),
                        timeout=15,
                    )
                    reference_report = json.loads((case / "report.json").read_bytes())
                    reference_manifest_raw = (case / "manifest.json").read_bytes()
                    reference_manifest = json.loads(reference_manifest_raw)
                    independent_digest = hashlib.sha256(reference_manifest_raw).hexdigest()
                    self.assertEqual(receipt.read_bytes(), (independent_digest + "\n").encode())
                    self.assertIn(independent_digest.encode(), verification)
                    self.assertEqual(actual["report"], reference_report)
                    # Native serde manifest uses compact insertion-ordered ASCII for these fixtures.
                    actual_raw = json.dumps(
                        actual["manifest"], ensure_ascii=True, separators=(",", ":")
                    ).encode()
                    self.assertEqual(
                        actual["integrity"]["receipt_sha256"], hashlib.sha256(actual_raw).hexdigest()
                    )
                    actual_manifest = dict(actual["manifest"])
                    self.assertIs(type(actual_manifest.pop("created_utc_micros")), int)
                    self.assertIs(type(reference_manifest.pop("created_utc_micros")), int)
                    self.assertEqual(actual_manifest, reference_manifest)
                    for name, digest in actual_manifest["files"].items():
                        self.assertEqual(hashlib.sha256((case / name).read_bytes()).hexdigest(), digest)
                self.assertEqual(actual["integrity"]["receipt_trust"], "unsigned_ephemeral")
                self.assertEqual(actual["integrity"]["engine_version"], "dfir-lab 0.3.1")
                self.assertTrue(actual["integrity"]["replay_verified"])
                self.assertTrue(actual["integrity"]["receipt_verified"])
                r = actual["report"]
                self.assertEqual(
                    (r["lines"], len(r["observations"]), len(r["candidates"]), len(r["issues"])), counts
                )
                self.assertEqual(r["omitted_candidates"], 0)
                self.assertEqual(r["source_sha256"], hashes[relative])
                self.assertLessEqual(
                    len(json.dumps(actual, ensure_ascii=True, separators=(",", ":")).encode()), 8192
                )
            same = ids["journal"]
            for fixture, event in (
                ("late-evidence", EVENT),
                ("late-arrival", MISSED),
                ("lost-context", SHIFT),
                ("finance-mailbox", EXPOSURE),
            ):
                self.assertEqual(request(port, self.secret, same, payload(fixture, event))[0], 409)
                self.assertEqual(
                    request(port, self.secret, secrets.token_hex(16), payload(fixture, DFIR))[0], 400
                )
                self.assertEqual(
                    request(port, self.secret, secrets.token_hex(16), payload("journal", event))[0], 400
                )
            for key in ("../private.log", "https://example.invalid", "unknown"):
                self.assertEqual(
                    request(port, self.secret, secrets.token_hex(16), payload(key, DFIR))[0], 400
                )
            for extra in ("path", "command", "args", "receipt", "format"):
                bad = json.dumps(
                    {"version": 1, "event": DFIR, "fixture": "journal", extra: "not-allowed"}
                ).encode()
                self.assertEqual(request(port, self.secret, secrets.token_hex(16), bad)[0], 400)
        with self.real_process() as port:
            ident = ids["journal"]
            reply = request(port, self.secret, ident, payload("journal", DFIR))
            self.assertEqual(reply[0], 202)
            self.assertTrue(reply[1]["duplicate"])
            self.assertEqual(status(port, self.secret, ident)[1]["attempts"], 1)
            with closing(sqlite3.connect(self.state / "events.sqlite3")) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM deliveries").fetchone()[0], 3)
                self.assertEqual(db.execute("SELECT count(*) FROM audit").fetchone()[0], 9)

    def test_dfir_pin_binary_version_integrity_receipt_and_cleanup(self):
        with tempfile.TemporaryDirectory(dir=self.root) as temp:
            with self.assertRaisesRegex(ValueError, "executable integrity"):
                DfirAdapter(DFIR_CHECKOUT, "0" * 64, temp)
        with tempfile.TemporaryDirectory(dir=self.root) as temp:
            adapter = DfirAdapter(DFIR_CHECKOUT, DFIR_SHA256, temp)
            self.assertEqual(list(adapter.cases), ["journal", "auth", "audit"])
            self.assertEqual(list(adapter.snapshot.iterdir()), [adapter.binary])
            self.assertEqual(
                command(adapter.binary, ["--version"], adapter.snapshot).strip(), b"dfir-lab 0.3.1"
            )
            self.assertTrue(adapter.review("audit")["integrity"]["receipt_verified"])
            self.assertEqual(list(adapter.snapshot.iterdir()), [adapter.binary])
            with patch("dfir_adapter.command", side_effect=ValueError("command failed")):
                with self.assertRaisesRegex(ValueError, "command failed"):
                    adapter.review("journal")
            self.assertEqual(list(adapter.snapshot.iterdir()), [adapter.binary])
            original = command

            def wrong_receipt(binary, args, cwd, **kwargs):
                output = original(binary, args, cwd, **kwargs)
                if args[0] == "verify-v3":
                    (cwd / "receipt.sha256").write_bytes(b"0" * 65)
                return output

            with patch("dfir_adapter.command", side_effect=wrong_receipt):
                with self.assertRaisesRegex(ValueError, "receipt mismatch"):
                    adapter.review("journal")
            self.assertEqual(list(adapter.snapshot.iterdir()), [adapter.binary])
            with patch("dfir_adapter.MAX_FILE", 32):
                with self.assertRaisesRegex(ValueError, "bounded file"):
                    adapter.review("audit")
            self.assertEqual(list(adapter.snapshot.iterdir()), [adapter.binary])
            with patch("dfir_adapter.MAX_STDOUT", 1):
                with self.assertRaisesRegex(ValueError, "bound"):
                    command(adapter.binary, ["--version"], adapter.snapshot)
            self.assertGreater(MAX_STDOUT, 1)

    def test_signatures_schema_host_bounds_and_slow_body(self):
        store = Store(self.state / "events.sqlite3", capacity=3)
        with server_only(store, self.secret) as port:
            ident = secrets.token_hex(16)
            tests = [
                (401, dict(secret=secrets.token_bytes(32))),
                (401, dict(signature_body=b"tampered")),
                (401, dict(timestamp=int(time.time()) - 301)),
                # Leave enough time margin for the HTTP round trip at a second boundary.
                (401, dict(timestamp=int(time.time()) + 360)),
                (401, dict(overrides={"X-SOC-Signature": None})),
                (401, dict(overrides={"X-SOC-Delivery-ID": None})),
                (401, dict(overrides={"X-SOC-Timestamp": None})),
                (403, dict(overrides={"Host": "localhost"})),
                (400, dict(overrides={"Origin": "https://example.invalid"})),
                (400, dict(overrides={"Transfer-Encoding": "chunked"})),
                (400, dict(overrides={"Content-Encoding": "gzip"})),
                (415, dict(overrides={"Content-Type": "text/plain"})),
                (400, dict(body=b"not-json")),
                (
                    400,
                    dict(
                        body=b'{"version":1,"version":1,"event":"closurelens.review","fixture":"late-evidence"}'
                    ),
                ),
                (
                    400,
                    dict(body=b'{"version":true,"event":"closurelens.review","fixture":"late-evidence"}'),
                ),
                (400, dict(body=b'{"version":1,"event":"unknown","fixture":"late-evidence"}')),
                (400, dict(body=payload("../../private.json"))),
                (400, dict(body=payload("https://invalid.example"))),
                (
                    400,
                    dict(
                        body=b'{"version":1,"event":"closurelens.review","fixture":"late-evidence","case":{}}'
                    ),
                ),
                (413, dict(body=b"x" * (MAX_BODY + 1))),
                (404, dict(path="/arbitrary")),
            ]
            for code, overrides in tests:
                with self.subTest(overrides=overrides):
                    params = {
                        "port": port,
                        "secret": self.secret,
                        "ident": ident,
                        "body": payload(),
                        **overrides,
                    }
                    self.assertEqual(request(**params)[0], code)
            self.assertEqual(status(port, self.secret, ident)[0], 404)
            self.assertEqual(
                request(
                    port,
                    self.secret,
                    ident,
                    method="GET",
                    path="/events/" + ident,
                    overrides={"X-SOC-Signature": None},
                )[0],
                401,
            )
            with socket.create_connection(("127.0.0.1", port), timeout=8) as raw_socket:
                raw_socket.sendall(
                    f"POST /events HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\nContent-Length: 1\r\nContent-Length: 2\r\n\r\n".encode()
                )
                with raw_socket.makefile("rb") as stream:
                    self.assertIn(b" 400 ", stream.readline())
            with socket.create_connection(("127.0.0.1", port), timeout=8) as s:
                s.settimeout(REQUEST_TIMEOUT + 3)
                s.sendall(
                    f"POST /events HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\nContent-Length: 100\r\n\r\nx".encode()
                )
                start = time.monotonic()
                try:
                    response = s.recv(1)
                except ConnectionResetError:
                    response = b""
                self.assertEqual(response, b"")
                self.assertLess(time.monotonic() - start, REQUEST_TIMEOUT + 2)

    def test_atomic_concurrency_duplicate_conflict_and_capacity(self):
        store = Store(self.state / "events.sqlite3", capacity=2, total_limit=3)
        with server_only(store, self.secret) as port:
            ident = secrets.token_hex(16)
            with ThreadPoolExecutor(max_workers=6) as pool:
                responses = list(
                    pool.map(lambda _: request(port, self.secret, ident, payload()), range(12))
                )
            self.assertTrue(all(x[0] == 202 for x in responses))
            self.assertEqual(sum(not x[1]["duplicate"] for x in responses), 1)
            self.assertEqual(request(port, self.secret, ident, payload("phishing"))[0], 409)
            second = secrets.token_hex(16)
            self.assertEqual(request(port, self.secret, second, payload())[0], 202)
            self.assertEqual(request(port, self.secret, secrets.token_hex(16), payload())[0], 503)
            # Complete one slot, admit third, then full lifetime retention even after terminal.
            for _ in range(2):
                row = store.claim()
                store.finish(row[0], row[-1], {"synthetic": True})
            third = secrets.token_hex(16)
            self.assertEqual(request(port, self.secret, third, payload())[0], 202)
            row = store.claim()
            store.finish(row[0], row[-1], {"synthetic": True})
            self.assertEqual(request(port, self.secret, secrets.token_hex(16), payload())[0], 503)
            self.assertEqual(request(port, self.secret, ident, payload())[0], 202)
            with closing(sqlite3.connect(store.path)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM deliveries").fetchone()[0], 3)

    def test_recovery_failure_retry_and_exclusive_lock(self):
        ident = secrets.token_hex(16)
        with state_lock(self.state):
            store = Store(self.state / "events.sqlite3")
            store.accept(ident, hashlib.sha256(payload()).hexdigest(), EVENT, "late-evidence", REVISION)
            self.assertEqual(store.claim()[-1], 1)
            with self.assertRaises(OSError):
                with state_lock(self.state):
                    pass
        # A crashed worker's running job is reclaimed exactly once; terminal after max attempts.
        with state_lock(self.state):
            store = Store(self.state / "events.sqlite3")
            self.assertEqual(store.status(ident)["state"], "pending")

            class Failing:
                def review(self, fixture):
                    raise ValueError("internal failure text must not be recorded")

            worker = Worker(store, {EVENT: Failing()})
            with server_only(store, self.secret) as port:
                worker.start()
                try:
                    failed = wait_terminal(port, self.secret, ident)
                    self.assertEqual(failed["state"], "failed")
                    self.assertEqual(failed["attempts"], 2)
                    self.assertIsNone(failed["result"])
                    fresh = secrets.token_hex(16)
                    self.assertEqual(request(port, self.secret, fresh, payload())[0], 202)
                    self.assertEqual(wait_terminal(port, self.secret, fresh)["attempts"], 2)
                finally:
                    worker.stopping.set()
                    worker.join(5)
            with closing(sqlite3.connect(store.path)) as db:
                self.assertNotIn("internal failure", str(db.execute("SELECT * FROM audit").fetchall()))

    def test_nonblocking_worker_and_running_queue_backpressure(self):
        store = Store(self.state / "events.sqlite3", capacity=2)
        started = threading.Event()
        proceed = threading.Event()

        class HeldWorker:
            def review(self, fixture):
                started.set()
                if not proceed.wait(10):
                    raise TimeoutError()
                return {"synthetic": True}

        worker = Worker(store, {EVENT: HeldWorker()})
        with server_only(store, self.secret) as port:
            worker.start()
            try:
                first = secrets.token_hex(16)
                t = time.monotonic()
                self.assertEqual(request(port, self.secret, first, payload())[0], 202)
                self.assertLess(time.monotonic() - t, 3)
                self.assertTrue(started.wait(3))
                self.assertEqual(status(port, self.secret, first)[1]["state"], "running")
                second = secrets.token_hex(16)
                self.assertEqual(request(port, self.secret, second, payload())[0], 202)
                self.assertEqual(request(port, self.secret, secrets.token_hex(16), payload())[0], 503)
                proceed.set()
                self.assertEqual(wait_terminal(port, self.secret, first)["state"], "completed")
                self.assertEqual(wait_terminal(port, self.secret, second)["state"], "completed")
            finally:
                proceed.set()
                worker.stopping.set()
                worker.join(5)

    def test_worker_result_bound(self):
        store = Store(self.state / "events.sqlite3")
        ident = secrets.token_hex(16)

        class Oversize:
            def review(self, fixture):
                return {"synthetic": "x" * (256 * 1024 + 1)}

        worker = Worker(store, {EVENT: Oversize()})
        with server_only(store, self.secret) as port:
            worker.start()
            try:
                self.assertEqual(request(port, self.secret, ident, payload())[0], 202)
                result = wait_terminal(port, self.secret, ident)
                self.assertEqual(result["state"], "failed")
                self.assertEqual(result["attempts"], 2)
                self.assertIsNone(result["result"])
            finally:
                worker.stopping.set()
                worker.join(5)

    def test_actual_subprocess_timeout_and_oversize(self):
        with tempfile.TemporaryDirectory(dir=self.root) as temp:
            adapter = ReviewAdapter(CHECKOUT, temp)
            # Test-only private snapshot mutation exercises actual subprocess controls.
            # Never alter the pinned checkout or source in the production gateway.
            module = adapter.snapshot / "closurelens_review" / "__init__.py"
            module.write_text("import time\ndef analyze(payload):\n    time.sleep(10)\n", encoding="utf-8")
            with patch("adapter.ENGINE_TIMEOUT", 0.25), self.assertRaisesRegex(ValueError, "timeout"):
                adapter.review("late-evidence")
            module.write_text(
                "def analyze(payload):\n    return {'oversize':'x'*300000}\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "bound"):
                adapter.review("late-evidence")

    def test_source_integrity(self):
        with tempfile.TemporaryDirectory(dir=self.root) as temp:
            adapter = ReviewAdapter(CHECKOUT, temp)
            self.assertEqual(list(adapter.cases), DEMOS)
            self.assertFalse((adapter.snapshot / "closurelens_review/mcp_server.py").exists())
            with self.assertRaises(ValueError):
                ReviewAdapter(".", temp)
            path = Path(temp).resolve() / "fake.py"
            path.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "integrity"):
                verified_bytes(Path(temp).resolve(), "fake.py", "0" * 64)


if __name__ == "__main__":
    unittest.main()
