"""Run both CLIs against the paired synthetic scenario, without starting servers."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MS = HERE.parent / "MissedSignal-Public"


def cli(folder, case):
    out = subprocess.check_output([sys.executable, str(folder / "app.py"), str(case)])
    return json.loads(out)


def main():
    report = cli(MS, MS / "examples/01 Late arrival.json")
    assert report["runs"][0]["result"] == "LATE_ARRIVAL"
    assert report["trial"][1]["result"] == "MATCH"
    case = HERE / "examples/01 Late evidence.json"
    baseline = cli(HERE, case)
    payload = json.loads(case.read_text(encoding="utf8"))
    payload["detection"] = report
    with tempfile.TemporaryDirectory() as td:
        merged = Path(td) / "paired.json"
        merged.write_text(json.dumps(payload), encoding="utf8")
        result = cli(HERE, merged)
    assert "LATE_ARRIVAL" in result["detection_context"]
    assert result["changes"] == ["C0 · SUPPORTED → CONTRADICTED"]
    assert result["claims"] == baseline["claims"]
    assert result["coverage"] == baseline["coverage"]
    assert result["claims"][0]["events"] == report["runs"][0]["late"] == ["EV-01"]
    assert result["handoff"][0]["late_matches"] == [{"event": "EV-01", "refs": ["E2"]}]
    assert result["handoff"][0]["attested_digest"] == report["input_sha256"]
    assert result["quality"] == baseline["quality"]
    other = cli(MS, MS / "examples/15 Shared dependency.json")
    payload.update(case_id=other["case_id"], detection=other)
    with tempfile.TemporaryDirectory() as td:
        merged = Path(td) / "related.json"
        merged.write_text(json.dumps(payload), encoding="utf8")
        related = cli(HERE, merged)
    assert {x["profile"] for x in related["handoff"]} == {"qradar", "sentinel", "splunk"}
    assert all(not x["late_matches"] for x in related["handoff"])
    assert related["coverage"] == baseline["coverage"]
    print("LAB-001 paired CLI check passed: late EV-01, changed C0, no inferred log gap.")


if __name__ == "__main__":
    main()
