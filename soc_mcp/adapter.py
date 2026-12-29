"""Verified local-engine adapter. No network or caller-controlled paths."""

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
MAX_INPUT = 64 * 1024
MAX_OUTPUT = 2 * 1024 * 1024
TIMEOUT = 15


def environment():
    # Required Windows process settings only; do not inherit tokens, proxies, model settings or Python paths.
    result = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "TEMP", "TMP") if k in os.environ}
    result.update(
        PYTHON_DOTENV_DISABLED="1",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_TERMINAL_PROMPT="0",
    )
    return result


def no_redirect(path):
    if not path.is_absolute() or ".." in path.parts or str(path).startswith(("//", "\\\\")):
        raise ValueError("An absolute, normalized checkout path is required")
    for part in (path, *path.parents):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("Redirected paths are not permitted")
    return path


def verified_bytes(root, relative, expected):
    path = no_redirect(root / relative)
    if not path.is_file() or path.stat().st_size > MAX_OUTPUT:
        raise ValueError("Invalid pinned source file")
    raw = path.read_bytes()
    if len(raw) > MAX_OUTPUT or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Pinned source integrity check failed")
    return raw


class EngineAdapter:
    def __init__(self, key, checkout, scratch):
        self.spec = MANIFEST[key]
        self.key = key
        root = no_redirect(Path(checkout))
        if not root.is_dir() or not no_redirect(root / ".git").is_dir():
            raise ValueError("A regular standalone Git clone is required")
        git = shutil.which("git")
        if not git:
            raise ValueError("Git is required to verify the checkout")
        # Read-only revision lookup; no hooks, fetch, credential helper or shell.
        proc = subprocess.run(
            [git, "-c", "core.fsmonitor=false", "-C", str(root), "rev-parse", "--verify", "HEAD"],
            env=environment(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=5,
            check=True,
        )
        if proc.stdout.decode("ascii").strip() != self.spec["commit"]:
            raise ValueError("Standalone checkout is not the pinned commit")
        self.snapshot = Path(scratch) / key
        self.snapshot.mkdir()
        self.demos = {}
        # Only hash-verified explicit modules enter worker sys.path; arbitrary checkout files do not.
        for source in self.spec["sources"]:
            (self.snapshot / source).write_bytes(verified_bytes(root, source, self.spec["sha256"][source]))
        for name, relative in self.spec["demos"].items():
            raw = verified_bytes(root, relative, self.spec["sha256"][relative])
            if len(raw) > MAX_INPUT:
                raise ValueError("Demo exceeds input bound")
            self.demos[name] = raw

    def list_demos(self):
        return {
            "tool": self.key,
            "release": self.spec["release"],
            "commit": self.spec["commit"],
            "demos": list(self.demos),
            "synthetic_only": True,
        }

    def analyze(self, demo):
        if demo not in self.demos:
            raise ValueError("Unknown synthetic demo; use the demo list")
        raw = self.demos[demo]
        with tempfile.TemporaryFile() as input_file:
            input_file.write(raw)
            input_file.seek(0)
            cmd = [sys.executable, "-I", "-B", str(HERE / "worker.py"), str(self.snapshot)]
            with subprocess.Popen(
                cmd,
                cwd=self.snapshot,
                env=environment(),
                stdin=input_file,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            ) as proc:
                output = bytearray()
                overflow = threading.Event()

                def drain():
                    while chunk := proc.stdout.read(8192):
                        if len(output) + len(chunk) > MAX_OUTPUT:
                            overflow.set()
                            proc.kill()
                            return
                        output.extend(chunk)

                reader = threading.Thread(target=drain, daemon=True)
                reader.start()
                try:
                    proc.wait(timeout=TIMEOUT)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                    raise ValueError("Analysis timed out") from None
                finally:
                    reader.join(timeout=2)
                if reader.is_alive() or overflow.is_set() or proc.returncode:
                    raise ValueError("Analysis failed or exceeded output bound")
        result = json.loads(output)
        if (
            not isinstance(result, dict)
            or result.get("release") != self.spec["release"]
            or result.get("tool", "").casefold() != self.key
        ):
            raise ValueError("Invalid engine result")
        return result
