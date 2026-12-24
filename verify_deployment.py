"""Verify a local default deployment against the bundled synthetic case, with AI off."""

import argparse
import json
from pathlib import Path

import httpx

from closurelens_review import __version__ as RELEASE

NAME = "ClosureLens"
PORT = 8766
TARGET = "evidence"
CLOCKS = {
    "qradar": "deviceTime",
    "sentinel": "TimeGenerated",
    "splunk": "_time",
    "elastic": "@timestamp",
}
EXPECTED = {
    "Claims": 2,
    "Supported": 1,
    "Blockers": 2,
    "Changed": 1
}
HEADERS = {"X-Local-Review": "1"}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def released_json(response):
    body = response.raise_for_status().json()
    require(body.get("release") == RELEASE, f"Expected release {RELEASE} at {response.request.url.path}")
    return body


def envelope(profile, rows):
    """Build four export-shaped fixtures from the same synthetic rows."""
    key = CLOCKS[profile]
    records = [{key if k == "time" else k: v for k, v in row.items()} for row in rows]
    if profile == "qradar":
        return {"events": records}
    if profile == "sentinel":
        fields = sorted(set().union(*(r.keys() for r in records)))
        return {
            "tables": [{
                "name": "Results",
                "columns": [{"name": k} for k in fields],
                "rows": [[row.get(k) for k in fields] for row in records],
            }]
        }
    if profile == "splunk":
        return {"results": records, "preview": False}
    return {
        "hits": {
            "total": {"value": len(records), "relation": "eq"},
            "hits": [{"_source": r} for r in records],
        }
    }


def verify(client, pdf=False):
    for path, status in (("/health/live", "live"), ("/health/ready", "ready")):
        require(released_json(client.get(path))["status"] == status, path)
    info = released_json(client.get("/examples"))
    fixture = Path(__file__).resolve().parent / "examples" / "01 Late evidence.json"
    case = json.loads(fixture.read_text(encoding="utf8"))
    require(info["name"] == NAME and info["ai"] is False, "Expected this tool with local AI off")
    require(info["cases"][fixture.stem] == case, "Unexpected example content")
    require(client.post("/analyze", json={}).status_code == 403, "Missing request guard")
    response = released_json(client.post("/analyze", headers=HEADERS, json=case))
    require(response["tool"] == NAME and response["metrics"] == EXPECTED, "Unexpected finding")
    invalid = client.post("/analyze", headers=HEADERS, json=dict(case, subject="\u200b"))
    require(invalid.status_code == 422, "Expected rejection of an invisible subject")
    require(client.post("/explain", headers=HEADERS, json=case).status_code == 409, "AI enabled")

    *prior, receipt = case["evidence"]
    before = {**case, TARGET: prior}
    rows = receipt["events"]
    settings = {k: v for k, v in receipt.items() if k != "events"}
    for profile in CLOCKS:
        upload = {
            "target": TARGET,
            "profile": profile,
            "data": json.dumps(envelope(profile, rows)),
            "settings": settings,
        }
        result = client.post(
            "/import", headers=HEADERS, json={"case": before, "upload": upload}
        ).raise_for_status().json()
        audit = result["audit"]
        require(audit["profile"] == profile and audit["rows"] == len(rows), profile)
        require(not audit["warnings"] and result["review"]["metrics"] == EXPECTED, profile)
        print(f"{NAME} / {profile} / {len(rows)} rows OK")

    for language in ("en", "zh-HK"):
        body = {"case": case, "options": {"language": language, "masked": True}}
        html = client.post("/reports/html", headers=HEADERS, json=body).raise_for_status()
        require(f'<html lang="{language}">' in html.text, f"HTML {language}")
        if pdf:
            doc = client.post("/reports/pdf", headers=HEADERS, json=body).raise_for_status()
            require(doc.content.startswith(b"%PDF-") and b"%%EOF" in doc.content[-128:], f"PDF {language}")
    require(client.get("/handoff/sample").status_code == 200, "Paired handoff")
    require(client.get("/workflow").status_code == 200, "Workflow")
    demo = client.get("/workflow/examples/05-soc").raise_for_status().json()
    graph = demo["view"]["graph"]
    require(len(graph["events"]) == 3 and graph["replay_links"] == 4, "Investigation graph")
    require(graph["timing"]["seconds"] == 840 and graph["missing_receipts"] == 1, "Trace matching")
    require(len({edge[k] for edge in graph["tools"] for k in ("source", "target")}) == 8, "Tool links")
    require({r["profile"] for r in demo["view"]["evidence"]} == set(CLOCKS), "Offline profiles")
    for language, title in (("en", "Investigation graph"), ("zh-HK", "調查關聯圖")):
        payload = {k: demo[k] for k in ("document", "revision")}
        payload["options"] = dict(language=language, masked=True, local_ai=False)
        report = client.post("/workflow/reports/html", headers=HEADERS, json=payload).raise_for_status()
        require(title in report.text and "outside.invalid" not in report.text, "Graph report " + language)
    print(f"{NAME} / offline graph / eight tools / four profiles / masked reports OK")
    exercise = client.get("/workflow/interview/story").raise_for_status().json()
    require(exercise["story"] and exercise["ai"] is False, "Offline interview")
    require(client.get("/workflow/interview/download").status_code == 200, "Portable interview")
    print(f"{NAME} / local AI off / masked en + zh-HK reports OK (PDF checked = {pdf})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--pdf", action="store_true", help="Render both PDF reports")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Invalid port")
    with httpx.Client(base_url=f"http://127.0.0.1:{args.port}", trust_env=False, timeout=45) as client:
        verify(client, args.pdf)
