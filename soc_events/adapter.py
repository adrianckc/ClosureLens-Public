"""Pinned standalone engine adapter; no runtime network, clone, build or shell."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import threading

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
MAX_FIXTURE = 64 * 1024
MAX_RESULT = 256 * 1024
ENGINE_TIMEOUT = 15


def clean_env():
    out = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "TEMP", "TMP") if k in os.environ}
    out.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_TERMINAL_PROMPT="0",
        PYTHON_DOTENV_DISABLED="1",
    )
    return out


def no_redirect(path):
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts or str(path).startswith(("//", "\\\\")):
        raise ValueError("Absolute non-redirected local path required")
    for part in (path, *path.parents):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("Redirected paths are forbidden")
    return path


def verified_bytes(root, relative, expected):
    p = no_redirect(root / relative)
    if not p.is_file() or p.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("Invalid pinned file")
    raw = p.read_bytes()
    if len(raw) > 2 * 1024 * 1024 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Pinned source integrity check failed")
    return raw


def pinned_checkout(checkout, commit):
    root = no_redirect(checkout)
    if not root.is_dir() or not no_redirect(root / ".git").is_dir():
        raise ValueError("Regular standalone Git clone required")
    git = shutil.which("git")
    if not git:
        raise ValueError("Git is required for checkout verification")
    result = subprocess.run(
        [git, "-c", "core.fsmonitor=false", "-C", str(root), "rev-parse", "--verify", "HEAD"],
        env=clean_env(),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=5,
        check=True,
    )
    if result.stdout.decode("ascii").strip() != commit:
        raise ValueError("Checkout is not the pinned engine commit")
    return root


class PinnedAdapter:
    def __init__(self, event, checkout, scratch):
        self.event = event
        self.spec = MANIFEST[event]
        root = pinned_checkout(checkout, self.spec["commit"])
        self.snapshot = Path(scratch) / event
        self.snapshot.mkdir()
        for relative in self.spec["sources"]:
            p = self.snapshot / relative
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(verified_bytes(root, relative, self.spec["sha256"][relative]))
        if "fixtures" in self.spec:
            relative = self.spec["fixtures"]
            cases = json.loads(verified_bytes(root, relative, self.spec["sha256"][relative]))
        else:
            cases = {
                name: json.loads(verified_bytes(root, relative, self.spec["sha256"][relative]))
                for name, relative in self.spec["fixture_files"].items()
            }
        if list(cases) != self.spec["ids"]:
            raise ValueError("Invalid fixture registry")
        self.cases = {
            k: json.dumps(v, ensure_ascii=True, allow_nan=False).encode("ascii") for k, v in cases.items()
        }
        if any(len(v) > MAX_FIXTURE for v in self.cases.values()):
            raise ValueError("Fixture too large")

    def review(self, fixture):
        raw = self.cases[fixture]
        with tempfile.TemporaryFile() as inp:
            inp.write(raw)
            inp.seek(0)
            with subprocess.Popen(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(HERE / "engine_worker.py"),
                    str(self.snapshot),
                    self.event,
                    str(self.spec["max_result"]),
                ],
                env=clean_env(),
                cwd=self.snapshot,
                stdin=inp,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            ) as proc:
                output = bytearray()
                exceeded = threading.Event()

                def drain():
                    while chunk := proc.stdout.read(8192):
                        if len(output) + len(chunk) > self.spec["max_result"]:
                            exceeded.set()
                            proc.kill()
                            return
                        output.extend(chunk)

                reader = threading.Thread(target=drain, daemon=True)
                reader.start()
                try:
                    proc.wait(timeout=ENGINE_TIMEOUT)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                    raise ValueError("Engine timeout") from None
                finally:
                    reader.join(timeout=2)
                if reader.is_alive() or exceeded.is_set() or proc.returncode:
                    raise ValueError("Engine failed or output bound exceeded")
        result = json.loads(output)
        if (
            not isinstance(result, dict)
            or result.get("release") != self.spec["release"]
            or result.get("tool") != self.spec["tool"]
        ):
            raise ValueError("Unexpected engine result")
        return result


class ReviewAdapter(PinnedAdapter):
    def __init__(self, checkout, scratch):
        super().__init__("closurelens.review", checkout, scratch)


class MissedSignalAdapter(PinnedAdapter):
    def __init__(self, checkout, scratch):
        super().__init__("missedsignal.replay", checkout, scratch)


class ShiftTraceAdapter(PinnedAdapter):
    def __init__(self, checkout, scratch):
        super().__init__("shifttrace.handover", checkout, scratch)


class ExposureLedgerAdapter(PinnedAdapter):
    def __init__(self, checkout, scratch):
        super().__init__("exposureledger.review", checkout, scratch)
