"""Verify seven pinned offline engines. Only imports internal to a snapshot become relative."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT / "workflow" / "upstream"
MANIFEST = VENDOR / "sources.json"
PINS = {
    "BlockImpact": ("fe2c91e929a7287573bf45c1e8201283728e841a", ("engine", "scope")),
    "ExposureLedger": ("79de9fcef113ed01739f1c53c2a910a9b9a39c5f", ("engine", "scope")),
    "QueueTwin": ("19b443ad2182fc893e8d5db1fa103760c13678d2", ("engine", "scope")),
    "SecondLook": ("be8759617f39dd940d8aeb4f202955291128fb06", ("engine", "scope", "extensions")),
    "SightImpact": ("31e5133e6cc409e3577c23a357f2678a09e32480", ("engine", "scope")),
    "MissedSignal": (
        "66c1c3e1adf6fa12ba3c4c114dfd33eacad7ed80",
        ("engine", "adapters", "diagnostics", "sigma_rules"),
    ),
    "ShiftTrace": ("e9c76165a46d42625cdfe15655624e7962626a92", ("engine", "scope", "extensions")),
}


def canonical(path):
    return path.read_text(encoding="utf8").replace("\r\n", "\n")


def normalized(source, modules):
    return re.sub(r"^from (" + "|".join(modules) + r") import ", r"from .\1 import ", source, flags=re.M)


def checksum(data):
    return sha256(data.encode("utf8")).hexdigest()


def verify(siblings=False):
    listed = json.loads(canonical(MANIFEST))
    if set(listed) != set(PINS):
        raise ValueError("Incorrect engine list")
    for name, (version, files) in PINS.items():
        entry = listed[name]
        if entry["commit"] != version or set(entry["files"]) != set(files):
            raise ValueError(f"Check the {name} pin")
        for stem in files:
            dest = VENDOR / name.lower() / (stem + ".py")
            actual = canonical(dest)
            original = re.sub(r"^from \.([a-z_]+) import ", r"from \1 import ", actual, flags=re.M)
            if checksum(original) != entry["files"][stem] or normalized(original, files) != actual:
                raise ValueError(f"Unexpected change to {name}/{stem}.py")
            if siblings and canonical(ROOT.parent / f"{name}-Public" / dest.name) != original:
                raise ValueError(f"Version drift in {name}/{stem}.py")
    if siblings:
        for name in PINS:
            if name != "MissedSignal":
                for filename in ("formats.py", "adapters.py"):
                    if canonical(ROOT / filename) != canonical(ROOT.parent / f"{name}-Public" / filename):
                        raise ValueError(f"Version drift in {name}/{filename}")
            for filename in (
                "stage_exchange.py",
                "StageTransfer.tsx",
                "stage_smoke.py",
                "test_stage_exchange.py",
            ):
                if canonical(ROOT / filename) != canonical(ROOT.parent / f"{name}-Public" / filename):
                    raise ValueError(f"Version drift in {name}/{filename}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--siblings", action="store_true", help="Also compare nearby standalone source files"
    )
    verify(parser.parse_args().siblings)
    print(f"Verified {len(PINS)} offline engines: {', '.join(sorted(PINS))}")
