"""Fixed synthetic Rust CLI bridge; no runtime builds, network or caller-supplied paths."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time

from adapter import MANIFEST, clean_env, no_redirect, pinned_checkout, verified_bytes

EVENT = "dfir.review"
VERSION = b"dfir-lab 0.3.1"
OPTIONS = {
    "journal": (),
    "auth": ("--year", "2025", "--offset", "+08:00", "--boot", "lab-boot"),
    "audit": ("--boot", "lab-boot"),
}
MAX_BINARY = 16 * 1024 * 1024
MAX_FIXTURE = 8192
MAX_FILE = 8192
MAX_STDOUT = 1024
TIMEOUT = 15
WARNING = "Synthetic review only; correlations do not prove compromise, causation, command completion or safety. Unsigned ephemeral receipt is not provenance or chain of custody."


def read_bounded(path, bound):
    path = no_redirect(path)
    if not path.is_file() or path.stat().st_size > bound:
        raise ValueError("Invalid bounded file")
    with path.open("rb") as stream:
        raw = stream.read(bound + 1)
    if len(raw) > bound:
        raise ValueError("File bound exceeded")
    return raw


def command(binary, args, cwd, timeout=TIMEOUT):
    if timeout <= 0:
        raise ValueError("DFIR command timeout")
    # The executable and all arguments are fixed by the adapter; isolated local cwd.
    with subprocess.Popen(
        [str(binary), *args],
        cwd=cwd,
        env=clean_env(),
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as proc:
        output = bytearray()
        exceeded = threading.Event()

        def drain():
            while chunk := proc.stdout.read(1024):
                if len(output) + len(chunk) > MAX_STDOUT:
                    exceeded.set()
                    proc.kill()
                    return
                output.extend(chunk)

        reader = threading.Thread(target=drain, daemon=True)
        reader.start()
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise ValueError("DFIR command timeout") from None
        finally:
            reader.join(timeout=2)
        if reader.is_alive() or exceeded.is_set() or proc.returncode:
            raise ValueError("DFIR command failed or output bound exceeded")
        return bytes(output)


class DfirAdapter:
    def __init__(self, checkout, expected_binary, scratch):
        self.spec = MANIFEST[EVENT]
        hashes = {record["path"]: record["sha256"] for record in self.spec["integrity"]}
        expected_paths = set(self.spec["sources"]) | set(self.spec["fixture_files"].values())
        if set(hashes) != expected_paths or len(hashes) != len(self.spec["integrity"]):
            raise ValueError("Invalid DFIR integrity manifest")
        root = pinned_checkout(checkout, self.spec["commit"])
        if not re.fullmatch(r"[a-f0-9]{64}", expected_binary):
            raise ValueError("Expected lowercase SHA-256")
        for relative in self.spec["sources"]:
            verified_bytes(root, relative, hashes[relative])
        self.cases = {}
        for fixture, relative in self.spec["fixture_files"].items():
            raw = read_bounded(root / relative, MAX_FIXTURE)
            if hashlib.sha256(raw).hexdigest() != hashes[relative]:
                raise ValueError("Fixture integrity check failed")
            self.cases[fixture] = raw
        if list(self.cases) != self.spec["ids"] or set(self.cases) != set(OPTIONS):
            raise ValueError("Invalid fixture registry")
        self.snapshot = Path(scratch) / EVENT
        self.snapshot.mkdir()
        name = "dfir-lab.exe" if os.name == "nt" else "dfir-lab"
        raw = read_bounded(root / "target" / "release" / name, MAX_BINARY)
        if hashlib.sha256(raw).hexdigest() != expected_binary:
            raise ValueError("DFIR executable integrity check failed")
        self.binary = self.snapshot / name
        self.binary.write_bytes(raw)
        self.binary.chmod(0o700)
        if command(self.binary, ["--version"], self.snapshot).strip() != VERSION:
            raise ValueError("Incorrect DFIR CLI version")

    def review(self, fixture):
        raw = self.cases[fixture]
        with tempfile.TemporaryDirectory(prefix="case-", dir=self.snapshot) as directory:
            tmp = Path(directory)
            source, case, receipt = tmp / "fixture", tmp / "case", tmp / "receipt.sha256"
            source.write_bytes(raw)
            deadline = time.monotonic() + TIMEOUT
            command(
                self.binary,
                ["analyze", str(case), fixture, str(source), *OPTIONS[fixture], "--receipt", str(receipt)],
                tmp,
                timeout=deadline - time.monotonic(),
            )
            verification = command(
                self.binary,
                ["verify-v3", str(case), "--receipt", str(receipt)],
                tmp,
                timeout=deadline - time.monotonic(),
            )
            manifest_raw = read_bounded(case / "manifest.json", 4096)
            receipt_raw = read_bounded(receipt, 65)
            digest = hashlib.sha256(manifest_raw).hexdigest()
            if receipt_raw != (digest + "\n").encode("ascii") or verification.strip() != (
                "Verified v0.3 case. Manifest SHA-256 " + digest
            ).encode("ascii"):
                raise ValueError("DFIR receipt mismatch")
            manifest = json.loads(manifest_raw)
            expected_names = {"evidence.raw", "report.json", "report.csv", "report.html"}
            if set(manifest["files"]) != expected_names or manifest["schema"] != "dfir-lab/0.3.0":
                raise ValueError("DFIR manifest mismatch")
            for name in expected_names:
                artifact = read_bounded(case / name, MAX_FILE)
                if hashlib.sha256(artifact).hexdigest() != manifest["files"][name]:
                    raise ValueError("DFIR artifact mismatch")
            report = json.loads(read_bounded(case / "report.json", MAX_FILE))
            if (
                report["source_sha256"] != hashlib.sha256(raw).hexdigest()
                or manifest["files"]["evidence.raw"] != report["source_sha256"]
            ):
                raise ValueError("DFIR fixture mismatch")
            result = {
                "tool": self.spec["tool"],
                "release": self.spec["release"],
                "fixture": fixture,
                "report": report,
                "manifest": manifest,
                "integrity": {
                    "engine_version": VERSION.decode("ascii"),
                    "replay_verified": True,
                    "receipt_verified": True,
                    "receipt_sha256": digest,
                    "receipt_trust": "unsigned_ephemeral",
                },
                "warning": WARNING,
            }
            if (
                len(json.dumps(result, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode())
                > self.spec["max_result"]
            ):
                raise ValueError("DFIR report bound exceeded")
        if Path(directory).exists():
            raise ValueError("DFIR cleanup failed")
        return result
