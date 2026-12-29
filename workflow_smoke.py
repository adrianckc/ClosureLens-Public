"""Exercise real workflow controls and downloads with only synthetic inputs."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import json


def download(page, selector):
    with page.expect_download(timeout=35000) as event:
        page.locator(selector).click()
    return event.value.path().read_bytes()


def field(page, key):
    return page.locator(f'dialog [name="{key}"]')


def fill(page, **values):
    for key, value in values.items():
        field(page, key).fill(value)


def preview(page):
    page.locator("[data-preview]").click()
    page.locator("dialog [data-testid=impact], dialog [role=alert]").first.wait_for()
    err = page.locator("dialog [role=alert]")
    assert not err.count(), err.inner_text()


def apply(page):
    page.locator("[data-apply]").click()
    page.locator("dialog").wait_for(state="detached")


def stage(page, name):
    page.locator(f'[data-view="{name}"]').click()


def edit(page, mode):
    page.locator(f'[data-edit="{mode}"]').first.click()
    page.locator("dialog").wait_for()


def pick(page, key):
    page.locator("[data-examples]").click()
    field(page, "sample").select_option(key)
    preview(page)
    apply(page)


def state(page, status):
    page.locator(f'[data-status="{status}"]').wait_for()


def fit(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.viewport_size
    assert page.locator(".tracks").evaluate_all(
        "xs => xs.every(el => el.scrollWidth <= el.clientWidth+1)"
    ), page.viewport_size


def raw_intake(page):
    page.locator("[data-intake]").click()
    field(page, "kind").select_option("raw")
    assert field(page, "profile").locator("option").count() == 12
    field(page, "profile").select_option("splunk")
    fill(
        page,
        tenant="blue-lab",
        subject="demo@example.invalid",
        case_id="WEB-401",
        rule_id="web-rule",
        field="outcome",
        value="success",
        source="Sample",
        raw="id,_time,available,outcome\nEV-01,1796119260,2026-12-01T10:08:00Z,success",
        runs="at,end,status,alerts\n2026-12-01T10:05:00Z,2026-12-01T10:05:00Z,ok,0",
        investigator="Analyst A",
        owner="Blue",
        start="2026-12-01T10:00:00Z",
        end="2026-12-01T10:05:00Z",
        reviewed="2026-12-01T10:06:00Z",
        as_of="2026-12-01T10:15:00Z",
    )
    field(page, "severity").select_option("high")
    field(page, "complete").check()
    field(page, "confirmed").check()
    field(page, "count.authentication").fill("0")
    field(page, "count.mfa").fill("0")
    preview(page)
    apply(page)
    assert page.locator("[data-case]").inner_text() == "WEB-401"
    state(page, "accept")
    stage(page, "review")
    edit(page, "evidence")
    field(page, "profile").select_option("sentinel")
    fill(
        page,
        id="RECEIPT-WEB",
        received="2026-12-01T10:09:00Z",
        raw=json.dumps(
            {
                "tables": [
                    {
                        "name": "PrimaryResult",
                        "columns": [{"name": n} for n in ("id", "TimeGenerated", "action")],
                        "rows": [["EV-01", "2026-12-01T10:01:00Z", "success"]],
                    }
                ]
            }
        ),
    )
    field(page, "confirmed").check()
    preview(page)
    apply(page)
    page.locator(".receipt.chosen").get_by_text("EV-01", exact=True).wait_for()
    stage(page, "detection")
    page.get_by_text("RECEIPT-WEB", exact=True).click()
    assert page.locator(".receipt.chosen").count() == 1


def export_checks(page, dest):
    stage(page, "reports")
    for lang in ("en", "zh-HK"):
        page.get_by_label("Report language").select_option(lang)
        for kind in ("html", "pdf"):
            raw = download(page, f'[data-download="{kind}"]')
            if kind == "html":
                doc = raw.decode("utf8")
                assert f'lang="{lang}"' in doc and "HKT" in doc and "<script" not in doc
                assert "SOC 調查流程" in doc if lang == "zh-HK" else "SOC investigation workflow" in doc
                assert doc.count("<article>") == 4
                assert all(s not in doc for s in ("blue-lab", "LAB-001", "example.invalid", "EV-01"))
            else:
                assert raw.startswith(b"%PDF-") and b"%%EOF" in raw[-1024:] and len(raw) > 10000
            (dest / f"workflow-{lang}.{kind}").write_bytes(raw)
    cases = {
        k: json.loads(download(page, f'[data-export="{k}"]'))
        for k in ("detection", "review", "shift", "replay", "findings", "draft")
    }
    assert cases["review"]["detection"] == cases["replay"]
    assert cases["findings"]["handoff"][0]["late_matches"] == [{"event": "EV-01", "refs": ["E2"]}]
    assert cases["shift"]["tenant"] == cases["draft"]["tenant"] == "blue-lab"


def shift_flow(page):
    stage(page, "shift")
    edit(page, "handover")
    fill(
        page, owner="Gold", at="2026-12-01T13:00:00Z", due="2026-12-01T19:00:00Z", note="Verify citations."
    )
    field(page, "confirmed").check()
    preview(page)
    assert page.locator(".preview-task").count() == 3
    page.locator("[data-back]").click()
    assert field(page, "owner").input_value() == "Gold"
    preview(page)
    page.locator("[data-cancel]").click()
    assert not json.loads(download(page, "[data-snapshot]"))["workspace"]["shift"]["commitments"]
    edit(page, "handover")
    fill(
        page, owner="Gold", at="2026-12-01T13:00:00Z", due="2026-12-01T19:00:00Z", note="Verify citations."
    )
    field(page, "confirmed").check()
    preview(page)
    apply(page)
    state(page, "accept")
    edit(page, "acknowledge")
    fill(page, owner="Other")
    page.locator("[data-preview]").click()
    page.locator("dialog [role=alert]").wait_for()
    fill(page, owner="Gold")
    preview(page)
    apply(page)
    state(page, "assigned")
    stage(page, "review")
    edit(page, "claim")
    fill(page, count="1")
    page.locator('input[name="refs"][value="E2"]').check()
    preview(page)
    apply(page)
    stage(page, "shift")
    edit(page, "resolve")
    page.locator('input[name="items"][value^="CL-CITATIONS-"]').check()
    assert page.locator('input[name="items"][value^="CL-OBSERVED-"]').is_disabled()
    fill(
        page,
        at="2026-12-01T14:00:00Z",
        owner="Gold",
        proof_id="Web-proof",
        source="Local attestation",
        event="2026-12-01T13:05:00Z",
        received="2026-12-01T13:15:00Z",
        reason="Read corrected citations.",
    )
    preview(page)
    apply(page)
    stage(page, "review")
    edit(page, "decision")
    # Check the option itself while the parent select remains usable for returns and escalation.
    assert (
        field(page, "action")
        .locator('option[value="approve"]')
        .evaluate("el=>el.disabled && el.matches(':disabled')")
    )
    field(page, "action").select_option("escalate")
    fill(page, reviewer="Sample QA", reason="Observed a sign-in. Keep this case active.")
    preview(page)
    apply(page)
    state(page, "escalated")
    raw = download(page, "[data-snapshot]")
    value = json.loads(raw)
    assert [x["action"] for x in value["history"]] == [
        "handover",
        "acknowledge",
        "claim",
        "resolve",
        "decision",
    ]
    pick(page, "04-carry")
    state(page, "handover")
    page.locator("[data-intake]").click()
    field(page, "document").set_input_files(
        {"name": "case.json", "mimeType": "application/json", "buffer": raw}
    )
    preview(page)
    apply(page)
    state(page, "escalated")
    assert json.loads(download(page, "[data-snapshot]")) == value


def sign_off(page):
    pick(page, "03-clear")
    state(page, "review")
    stage(page, "review")
    edit(page, "decision")
    field(page, "action").select_option("approve")
    fill(page, reviewer="Independent B", reason="Verified both scoped exports.")
    field(page, "confirmed").check()
    preview(page)
    apply(page)
    state(page, "approved")
    stage(page, "shift")
    edit(page, "close")
    fill(
        page,
        owner="Blue",
        at=(datetime.now(timezone.utc) + timedelta(minutes=1)).isoformat(),
        reason="Review complete.",
    )
    field(page, "confirmed").check()
    preview(page)
    apply(page)
    state(page, "closed")
    stage(page, "review")
    edit(page, "evidence")
    fill(
        page,
        id="E2",
        received="2026-12-01T10:17:00Z",
        cutoff="2026-12-01T10:19:00Z",
        raw="id,time,action\nEV-01,2026-12-01T10:01:00Z,success",
    )
    field(page, "confirmed").check()
    preview(page)
    apply(page)
    state(page, "recheck")
    assert "Reassess" in page.locator(".workspace").inner_text()


def queue_flow(page, dest):
    raw = download(page, "[data-snapshot]")
    stage(page, "queue")
    page.locator("[data-queue-samples]").click()
    page.locator("[data-queue-row]").first.wait_for()
    assert page.locator("[data-queue-row]").count() == 5
    page.locator(".language").click()
    page.wait_for_selector('html[lang="zh-HK"]')
    assert "工作逾期" in page.locator("[data-queue-row]").first.inner_text()
    page.locator(".language").click()
    page.wait_for_selector('html[lang="en"]')
    assert page.locator("[data-queue-row]").first.get_attribute("data-queue-row") == "LAB-004"
    page.locator(".toast").wait_for(state="hidden")
    page.screenshot(path=str(dest / "queue.png"), full_page=True)
    page.get_by_label("Filter SIEM").select_option("qradar")
    assert (
        page.locator("[data-queue-row]").count() == 2
        and page.locator('[data-queue-row="LAB-008"]').is_visible()
        and page.locator('[data-queue-row="LAB-015"]').is_visible()
    )
    page.get_by_label("Filter SIEM").select_option("elastic")
    rows = page.locator("[data-queue-row]")
    assert rows.count() == 1 and rows.first.get_attribute("data-queue-row") == "LAB-008"
    assert "Elastic" in rows.first.inner_text()
    page.get_by_label("Filter SIEM").select_option("")
    page.get_by_label("Filter status").select_option("overdue")
    assert page.locator("[data-queue-row]").count() == 1
    page.get_by_label("Queue report language").select_option("zh-HK")
    html = download(page, "[data-queue-report=html]").decode("utf8")
    assert "SOC 個案佇列" in html and "F04" in html and "F02" in html and "LAB-" not in html
    page.get_by_label("Queue report language").select_option("en")
    pdf = download(page, "[data-queue-report=pdf]")
    assert pdf.startswith(b"%PDF-") and b"%%EOF" in pdf[-1024:]
    page.locator("[data-inspect]").first.click()
    apply(page)
    state(page, "handover")
    carry = download(page, "[data-snapshot]")
    stage(page, "queue")
    page.get_by_label("Queue files").set_input_files(
        [
            {"name": f"{i}.json", "mimeType": "application/json", "buffer": file}
            for i, file in enumerate((raw, carry))
        ]
    )
    page.locator('[data-queue-row="WEB-401"]').wait_for()
    assert page.locator("[data-queue-row]").count() == 2
    for width in (320, 390, 768, 1280):
        page.set_viewport_size({"width": width, "height": 890})
        fit(page)
    page.get_by_label("Filter cases").fill("WEB-401")
    page.locator("[data-inspect]").click()
    apply(page)
    assert json.loads(download(page, "[data-snapshot]")) == json.loads(raw)


def exercise_workflow(browser, base, refresh=False):
    dest = Path("samples" if refresh else "tmp") / "workflow"
    dest.mkdir(parents=True, exist_ok=True)
    page = browser.new_page(viewport={"width": 1360, "height": 920}, reduced_motion="reduce")
    page.set_default_timeout(9000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request",
        lambda req: (
            errors.append("External request")
            if req.url.startswith("http") and not req.url.startswith(base + "/")
            else None
        ),
    )
    page.on(
        "response",
        lambda r: (
            errors.append(str(r.status) + " " + r.url) if (r.status >= 400 and r.status != 422) else None
        ),
    )
    page.goto(base + "/workflow?case=01-late")
    page.wait_for_load_state("networkidle")
    state(page, "evidence")
    assert "EV-01" in page.locator(".inspector").inner_text()
    page.screenshot(path=str(dest / "dashboard.png"), full_page=True)
    stage(page, "review")
    page.locator("[data-review-summary]").wait_for()
    failed = page.locator("[data-view=review] span").inner_text()
    assert page.locator("[data-failed-count]").inner_text() == failed
    page.locator("[data-jump-review-checks]").click()
    assert page.evaluate("document.activeElement.id === 'closure-checks'")
    n = page.locator(".receipt").count()
    assert n > 0
    page.locator("[data-receipt-search]").fill("nonexistent-synthetic-receipt")
    assert page.locator("[data-receipt-empty]").is_visible()
    assert page.locator("[data-receipt-count]").inner_text() == f"0 / {n}"
    page.locator("[data-receipt-clear]").click()
    assert page.locator("[data-receipt-count]").inner_text() == f"{n} / {n}"
    assert page.evaluate("document.activeElement.id === 'receipt-query'")
    stage(page, "overview")
    page.locator('[data-point="run"]').first.click()
    assert "Late arrival" in page.locator(".inspector").inner_text()
    page.keyboard.press("ArrowRight")
    assert "10:06:00" in page.locator(".inspector").inner_text()
    page.locator('[data-point="receipt"]').first.click()
    page.get_by_label("At this time").select_option("2")
    assert "100/100" in page.locator(".inspector").inner_text()
    page.get_by_label("Time zone").select_option("HKT")
    assert "18:06:00" in page.locator(".inspector").inner_text()
    export_checks(page, dest)
    stage(page, "overview")
    for lang in ("en", "zh-HK"):
        if lang == "zh-HK":
            page.locator(".language").click()
            page.wait_for_selector('html[lang="zh-HK"]')
        for width in (320, 390, 768, 1280):
            page.set_viewport_size({"width": width, "height": 880})
            for name in ("overview", "graph", "detection", "review", "analyses", "shift", "reports"):
                stage(page, name)
                page.wait_for_function(
                    "!document.querySelector('.tracks') || document.querySelector('.tracks').scrollWidth <= document.querySelector('.tracks').clientWidth+1"
                )
                fit(page)
                if name == "overview" and width == 390:
                    if page.get_by_label("Earlier times").is_enabled():
                        page.get_by_label("Earlier times").click()
                    page.get_by_label("Later times").click()
                    page.locator('[data-point="shift"]').last.click()
                    assert "Blue" in page.locator(".inspector").inner_text()
                    if lang == "zh-HK":
                        page.screenshot(path=str(dest / "mobile.png"), full_page=True)
    page.locator(".language").click()
    page.get_by_label("Time zone").select_option("UTC")
    pick(page, "02-mixed")
    stage(page, "detection")
    assert page.locator(".strip button").count() == 3
    assert "identity-feed" in page.locator(".workspace").inner_text()
    page.locator(".strip button").nth(1).click()
    edit(page, "trial")
    fill(page, minutes="15")
    preview(page)
    apply(page)
    page.get_by_text("Trial · 15m", exact=True).wait_for()
    edit(page, "events")
    field(page, "profile").select_option("qradar")
    fill(
        page,
        raw='{"events":[{"id":"AR-WEB","devicetime":1796119260000,"available":"2026-12-01T10:08:00Z","result":"success"}]}',
    )
    field(page, "confirmed").check()
    preview(page)
    apply(page)
    page.get_by_text("AR-WEB", exact=True).first.wait_for()
    pick(page, "01-late")
    shift_flow(page)
    sign_off(page)
    raw_intake(page)
    queue_flow(page, dest)
    assert not errors, errors
    page.close()
    print(
        "Workflow checks OK · 8 views, 4 widths, 2 languages, HTML/PDF, transfers, local closure, SIEM intake, queue"
    )
