"""Execute the pinned local synthetic engine snapshot; no user paths."""

import json
from pathlib import Path
import sys


def main():
    snapshot = Path(sys.argv[1])
    if len(sys.argv) != 2 or not snapshot.is_absolute():
        raise ValueError("Invalid worker invocation")
    data = sys.stdin.buffer.read(65537)
    if len(data) > 65536:
        raise ValueError("Input bound")
    sys.path.insert(0, str(snapshot))
    from closurelens_review import analyze

    result = json.dumps(
        analyze(json.loads(data)), ensure_ascii=True, allow_nan=False, separators=(",", ":")
    ).encode()
    if len(result) > 262144:
        raise ValueError("Output bound")
    sys.stdout.buffer.write(result)


if __name__ == "__main__":
    main()
