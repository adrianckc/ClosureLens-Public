"""Exercise both the original finding handoff and a scoped three-app round trip."""

from contextlib import contextmanager, ExitStack
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parent
TOOLS = ("MissedSignal", "ClosureLens", "ShiftTrace")


def serve():
    import uvicorn

    sys.path.insert(0, str(Path.cwd()))
    from app import app

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        cfg = uvicorn.Config(app, log_level="error", proxy_headers=False, access_log=False)
        server = uvicorn.Server(cfg)

        def listen():
            sys.stdin.readline()
            server.should_exit = True

        threading.Thread(target=listen, daemon=True).start()
        print(str(sock.getsockname()[1]), flush=True)
        server.run(sockets=[sock])


@contextmanager
def local_server(name):
    env = {k: v for k, v in os.environ.items() if k not in {"SOC_LOCAL_MODEL", "SOC_LOCAL_PORT"}}
    with subprocess.Popen(
        [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--serve"],
        cwd=ROOT.parent / f"{name}-Public",
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as p:
        try:
            port = int(p.stdout.readline().strip())
            yield f"http://127.0.0.1:{port}"
        finally:
            if p.poll() is None:
                p.stdin.write("stop\n")
                p.stdin.flush()
                try:
                    p.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    p.terminate()
                    p.wait(timeout=8)
            if p.returncode:
                raise RuntimeError(f"Local worker exit error for {name}")


def fetch(page, title):
    with page.expect_download() as event:
        page.get_by_text(title, exact=True).click()
    raw = event.value.path().read_bytes()
    return json.loads(raw), {
        "name": event.value.suggested_filename,
        "buffer": raw,
        "mimeType": "application/json",
    }


def stage_file(page, tool):
    from stage_smoke import check_stage

    file = check_stage(page, tool)
    packet = json.loads(file["buffer"])
    assert packet["tool"] == tool and packet["format"] == "soc-stage/v1"
    assert packet["case_id"] == "LAB-001"
    return file


def round_trip(page, roots, packets, original, after):
    from workflow_smoke import field, fill, edit, stage, preview, apply, download, state

    page.goto(roots[1] + "/workflow", wait_until="networkidle")
    page.locator("[data-intake]").click()
    field(page, "kind").select_option("start")
    fill(page, tenant="blue-lab", subject="demo@example.invalid")
    for key, packet in zip(("detection", "review", "shift"), packets, strict=True):
        field(page, key).set_input_files(packet)
    field(page, "confirmed").check()
    preview(page)
    apply(page)
    state(page, "evidence")
    stage(page, "reports")
    assert json.loads(download(page, "[data-export=replay]")) == original
    assert json.loads(download(page, "[data-export=findings]")) == after
    stage(page, "shift")
    edit(page, "handover")
    fill(
        page,
        owner="Gold",
        at="2026-12-01T13:00:00Z",
        due="2026-12-01T19:00:00Z",
        note="Review late evidence",
    )
    field(page, "confirmed").check()
    preview(page)
    assert page.locator(".preview-task").count() == 3
    apply(page)
    state(page, "accept")
    stage(page, "reports")
    raw = {k: download(page, f"[data-export={k}]") for k in ("detection", "review", "shift", "draft")}
    # Exercise the standalone input controls, never just the JSON serializers.
    for i, key in enumerate(("detection", "review", "shift")):
        page.goto(roots[i], wait_until="networkidle")
        page.locator(".metrics").first.wait_for()
        control = page.get_by_label("Open case JSON" if i == 0 else "Open case", exact=i != 0)
        with page.expect_response(roots[i] + "/analyze") as event:
            control.set_input_files(
                {"name": key + ".json", "mimeType": "application/json", "buffer": raw[key]}
            )
        assert event.value.ok, event.value.status
        page.wait_for_load_state("networkidle")
        exported, _ = fetch(page, "↓ Export findings")
        if key == "detection":
            assert exported == original
            # Native browser replays must also preserve IDs above JS Number's exact integer range.
            large = json.loads(raw[key])
            large["rows"][0]["id"] = 9007199254740993
            with page.expect_response(roots[i] + "/analyze") as precise:
                control.set_input_files(
                    {
                        "name": "precise.json",
                        "mimeType": "application/json",
                        "buffer": json.dumps(large).encode("utf8"),
                    }
                )
            assert precise.value.ok
            page.wait_for_load_state("networkidle")
            checked, _ = fetch(page, "↓ Export findings")
            assert checked["runs"][0]["late"] == ["9007199254740993"]
            snapshot = json.loads(stage_file(page, TOOLS[i])["buffer"])
            assert snapshot["case"]["rows"][0]["id"] == 9007199254740993
        elif key == "review":
            assert exported == after
        else:
            assert exported["draft"] == json.loads(raw["draft"])
            assert len(exported["open"]) == 3 and exported["hold"]
            assert exported["draft"]["owner_to_confirm"] == "Gold"
    print(
        "PASS · three scoped downloads -> unified dashboard -> three native reopenings and matching findings"
    )


def compare_engines(client, roots):
    from workflow.api import SAMPLES, example
    from workflow.core import analyze

    profiles = set()
    for key in SAMPLES:
        # Compare the complete standalone findings, including the receipt trace.
        result = analyze(example(key), include_trace=True)
        profiles.update(rule["profile"] for rule in result.view["rules"])
        for root, raw, expected in zip(
            roots,
            (result.workspace.detection, result.linked, result.workspace.shift),
            (result.detection, result.review, result.shift),
            strict=True,
        ):
            actual = (
                client.post(root + "/analyze", json=raw, headers={"X-Local-Review": "1"})
                .raise_for_status()
                .json()
            )
            if "input_sha256" not in expected:
                from stage_exchange import checksum

                expected = dict(expected, input_sha256=checksum(raw))
            assert actual == json.loads(json.dumps(expected)), (key, root)
    assert {"qradar", "sentinel", "splunk", "elastic"} <= profiles
    print(
        f"PASS · {len(SAMPLES)} workflows matched all three standalone APIs · profiles {sorted(profiles)}"
    )


def exercise():
    import httpx
    import time
    from verify_engines import verify
    from playwright.sync_api import sync_playwright

    verify(siblings=True)
    with ExitStack() as stack:
        roots = [stack.enter_context(local_server(k)) for k in TOOLS]
        with httpx.Client(trust_env=False, timeout=3) as http:
            for root in roots:
                for _ in range(150):
                    try:
                        if http.get(root + "/examples").raise_for_status().json()["ai"] is False:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.1)
                else:
                    raise RuntimeError("Server did not become ready with AI off")
            compare_engines(http, roots)
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(channel="msedge" if sys.platform == "win32" else None, headless=True)
        stack.callback(browser.close)
        page = browser.new_page(viewport={"width": 1380, "height": 920}, reduced_motion="reduce")
        page.set_default_timeout(12000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def guard(route):
            if not any(route.request.url.startswith(url + "/") for url in roots):
                errors.append("non-loopback request")
                route.abort()
            else:
                route.continue_()

        page.route("http**/*", guard)
        page.goto(roots[0], wait_until="networkidle")
        page.locator(".metrics").first.wait_for()
        original, findings = fetch(page, "↓ Export findings")
        assert original["tool"] == TOOLS[0] and original["case_id"] == "LAB-001"
        assert original["runs"][0]["late"] == ["EV-01"] and original["trial"][1]["result"] == "MATCH"
        packets = [stage_file(page, TOOLS[0])]
        page.goto(roots[1], wait_until="networkidle")
        page.locator(".metrics").first.wait_for()
        before, _ = fetch(page, "↓ Export findings")
        page.get_by_label("Attach MissedSignal report").set_input_files(findings)
        page.get_by_text("EV-01 → E2", exact=True).wait_for()
        page.get_by_text("Record an independent review", exact=True).click()
        page.get_by_label("Reviewer", exact=True).fill("QA")
        page.get_by_label("Rationale", exact=True).fill("Reconcile EV-01 and review the cited interval.")
        assert page.get_by_text("Record approval", exact=True).is_disabled()
        after, report = fetch(page, "↓ Export findings")
        assert after["handoff"][0]["attested_digest"] == original["input_sha256"]
        assert after["handoff"][0]["late_matches"] == [{"event": "EV-01", "refs": ["E2"]}]
        assert all(before[k] == after[k] for k in ("claims", "coverage", "quality", "gates"))
        failed = sorted(k for k, v in after["gates"].items() if not v)
        assert failed == ["CITATIONS", "CLAIMS", "OBSERVED"]
        packets.append(stage_file(page, TOOLS[1]))
        page.goto(roots[2], wait_until="networkidle")
        page.get_by_label("Scenario", exact=True).select_option(label="04 Review intake")
        page.get_by_text("No commitments registered.", exact=False).wait_for()
        packets.append(stage_file(page, TOOLS[2]))
        page.get_by_text("Bring in ClosureLens review gaps").click()
        page.get_by_label("I verified the tenant").check()
        page.get_by_label("Due", exact=True).fill("2026-12-03T08:00:00Z")
        page.get_by_label("ClosureLens JSON").set_input_files(report)
        page.get_by_role("button", name="Add review work").click()
        page.get_by_text("ClosureLens / CLAIMS", exact=True).first.wait_for()
        draft, _ = fetch(page, "Save handover draft ↓")
        assert not draft["acknowledged"] and draft["case_id"] == before["case_id"]
        assert sorted(j["detail"].split(" / ")[1] for j in draft["work"]) == failed
        round_trip(page, roots, packets, original, after)
        assert not errors, errors
        print(
            "PASS · LAB-001 · MissedSignal EV-01 -> ClosureLens E2 · 3 failed gates -> ShiftTrace 3 pending items · AI off"
        )
    print("Local workers stopped")


if __name__ == "__main__":
    if sys.argv[1:] == ["--serve"]:
        serve()
    else:
        exercise()
