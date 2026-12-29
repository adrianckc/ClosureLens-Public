"""Execute the pinned local synthetic engine snapshot; no user paths."""

import json
from pathlib import Path
import sys


def main():
    if len(sys.argv) != 4:
        raise ValueError("Invalid worker invocation")
    snapshot = Path(sys.argv[1])
    event, bound = sys.argv[2], int(sys.argv[3])
    if not snapshot.is_absolute() or (event, bound) not in (
        ("closurelens.review", 262144),
        ("missedsignal.replay", 32768),
        ("shifttrace.handover", 8192),
        ("exposureledger.review", 8192),
    ):
        raise ValueError("Invalid worker invocation")
    data = sys.stdin.buffer.read(65537)
    if len(data) > 65536:
        raise ValueError("Input bound")
    sys.path.insert(0, str(snapshot))
    if event == "closurelens.review":
        from closurelens_review import analyze
    else:
        from engine import analyze

    result = json.dumps(
        analyze(json.loads(data)), ensure_ascii=True, allow_nan=False, separators=(",", ":")
    ).encode()
    if len(result) > bound:
        raise ValueError("Output bound")
    sys.stdout.buffer.write(result)


if __name__ == "__main__":
    main()
