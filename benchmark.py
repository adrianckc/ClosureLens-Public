"""Repeatable accuracy and cost check for synthetic cases. No server, browser or model."""

import argparse
import gc
import json
import platform
import statistics
import time
import tracemalloc
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from engine import RELEASE, analyze


def control():
    return json.loads(Path("examples/06 Control.json").read_text(encoding="utf-8"))


def paired(rows):
    """Half are distinct sign-ins. Each has a second receipt from a different profile."""
    if rows <= 0 or rows > 20_000 or rows % 2:
        raise ValueError("Choose an even row count from 2 to 20,000")
    case = control()
    receipt = case["evidence"][0]
    receipt.update(
        profile="qradar",
        events=[
            dict(id=f"R-{i:05}", action="success", time=f"2026-12-01T10:01:{i % 60:02}Z")
            for i in range(rows // 2)
        ],
    )
    second = deepcopy(receipt)
    second.update(id="copy", profile="elastic", received="2026-12-01T10:08:00Z")
    case["evidence"].append(second)
    case["claims"][0].update(count=rows // 2, refs=["E0", "copy"])
    return case


def verify_examples():
    results = []
    for filename, expected in zip(sorted(Path("examples").glob("*.json")), [2, 1, 1, 2, 2, 0], strict=True):
        result = analyze(json.loads(filename.read_text(encoding="utf-8")))
        if len(result["blockers"]) != expected or result["review"]["state"] != "pending":
            raise RuntimeError(f"Unexpected review outcome for {filename.name}")
        results.append(result["metrics"])
    if results[0] != dict(Claims=2, Supported=1, Changed=1, Blockers=2):
        raise RuntimeError("Late evidence control failed")
    return results


def measure(rows, repeats, *, compact=False):
    case = paired(rows)
    raw = json.dumps(case, sort_keys=True, separators=(",", ":")).encode()
    if len(raw) > 4_000_000:
        raise RuntimeError("Outside the supported case size")
    # The default invocation also works on the unmodified v2.0 checkout.
    options = {"include_trace": False} if compact else {}
    reference = analyze(case, **options)
    # Correctly stated positive counts still need human attention.
    if (
        reference["claims"][0]["observed"] != rows // 2
        or reference["metrics"] != dict(Claims=2, Supported=2, Changed=1, Blockers=1)
        or reference["gates"]["OBSERVED"]
        or reference["review"]["state"] != "pending"
    ):
        raise RuntimeError("Repeated events or the review gate were miscounted")
    times = []
    for _ in range(repeats):
        begin = time.perf_counter_ns()
        result = analyze(case, **options)
        times.append((time.perf_counter_ns() - begin) / 1e6)
        if result != reference:
            raise RuntimeError("Non-repeatable result")
    gc.collect()
    tracemalloc.start()
    try:
        analyze(case, **options)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return dict(
        rows=rows,
        distinct=rows // 2,
        sha256=sha256(raw).hexdigest(),
        input_bytes=len(raw),
        result_bytes=len(json.dumps(reference, separators=(",", ":")).encode()),
        median_ms=round(statistics.median(times), 3),
        samples_ms=[round(t, 3) for t in times],
        peak_python_bytes=peak,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, nargs="+", default=[200, 2_000, 20_000])
    parser.add_argument("--repeats", type=int, choices=range(1, 11), default=5)
    parser.add_argument("--compact", action="store_true", help="Omit the trace index on 2.1+")
    args = parser.parse_args()
    if len(args.rows) > 10:
        parser.error("Use at most ten sizes per run")
    if any(n < 2 or n > 20_000 or n % 2 for n in args.rows):
        parser.error("Choose even sizes from 2 to 20,000")
    print(
        json.dumps(
            dict(
                release=RELEASE,
                python=platform.python_version(),
                os=platform.system(),
                compact=args.compact,
                examples=verify_examples(),
                measurements=[measure(n, args.repeats, compact=args.compact) for n in args.rows],
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
