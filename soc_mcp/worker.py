"""Fixed internal worker. Runs a single verified snapshot's existing analyzer."""

import json
from pathlib import Path
import sys

MAX_INPUT = 64 * 1024
MAX_OUTPUT = 2 * 1024 * 1024


def main():
    if len(sys.argv) != 2:
        raise ValueError("Invalid worker invocation")
    snapshot = Path(sys.argv[1])
    if not snapshot.is_absolute():
        raise ValueError("Invalid snapshot")
    data = sys.stdin.buffer.read(MAX_INPUT + 1)
    if len(data) > MAX_INPUT:
        raise ValueError("Input bound")
    sys.path.insert(0, str(snapshot))
    from engine import analyze

    result = analyze(json.loads(data))
    output = json.dumps(result, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii")
    if len(output) > MAX_OUTPUT:
        raise ValueError("Output bound")
    sys.stdout.buffer.write(output)


if __name__ == "__main__":
    main()
