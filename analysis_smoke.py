"""Browser contract for the eight-tool investigation using only the synthetic LAB-008 case."""

import json
from pathlib import Path

from stage_exchange import STUDIES
from workflow_smoke import apply, download, edit, field, fill, fit, preview, stage, state

PRIMARY = {"MissedSignal": "detection", "ClosureLens": "review", "ShiftTrace": "shift"}


def snapshot(page):
    return json.loads(download(page, "[data-snapshot]"))


def payload(name, data):
    return {"name": name + ".json", "buffer": data, "mimeType": "application/json"}


def choose(page, name):
    control = page.get_by_label("Choose analysis")
    if control.is_visible():
        control.select_option(name)
    else:
        page.locator(f"[data-analysis={name}]").click()
    page.locator(f"[data-active-study={name}]").wait_for()
    fit(page)


def collect(page, kind="stage"):
    stage(page, "reports")
    files = {name: payload(name, download(page, f"[data-export={key}]")) for name, key in PRIMARY.items()}
    for name in STUDIES:
        raw = download(page, f'[data-analysis-export="{name}-{kind}"]')
        files[name] = payload(name, raw)
    return files


def combine(page, files):
    page.locator("[data-intake]").click()
    field(page, "kind").select_option("start")
    fill(page, tenant="blue-lab", subject="finance@blue.example")
    for name, key in PRIMARY.items():
        field(page, key).set_input_files(files[name])
    field(page, "studies").set_input_files([files[n] for n in STUDIES])
    field(page, "confirmed").check()
    preview(page)
    assert page.locator("[data-preview-study]").count() == 5
    apply(page)
    state(page, "evidence")
    assert page.locator("[data-analysis-row]").count() == 5


def propose(page, tool):
    field(page, "confirmed").check()
    preview(page)
    page.locator(f"[data-preview-study={tool}]").wait_for()


def explore(page):
    page.locator("[data-point=analysis]").first.click()
    assert any(n in page.locator(".inspector").inner_text() for n in STUDIES)
    page.locator("[data-analysis-row=ExposureLedger]").click()
    assert page.locator("[data-message]").count() == 6
    page.get_by_label("Next messages").click()
    assert not page.locator("[data-message=M02]").count()
    page.get_by_label("Find message or linked trace").fill("t01")
    assert page.locator("[data-message]").count() == 1 and page.locator("[data-message=M02]").is_visible()
    page.get_by_label("Find message or linked trace").clear()
    page.get_by_label("Delivery outcome").select_option("confirmed")
    assert page.locator("[data-message]").count() == 2
    assert "T01" in page.locator("[data-message=M02]").inner_text()
    assert "T01" not in page.locator("[data-message=M06]").inner_text()
    page.locator("[data-cross=review]").click()
    assert "T01" in page.locator("details.chosen[open]").inner_text()
    stage(page, "analyses")
    page.locator("[data-cross=BlockImpact]").click()
    page.locator("[data-active-study=BlockImpact]").wait_for()
    before = snapshot(page)
    edit(page, "plan")
    field(page, "domain").select_option("outside.invalid")
    fill(page, review_days="3", issued="2026-11-27T16:00:00Z", expires="2026-12-04T16:00:00Z")
    field(page, "confidence").select_option("high")
    propose(page, "BlockImpact")
    page.locator("[data-cancel]").click()
    assert snapshot(page) == before
    edit(page, "plan")
    fill(page, review_days="3")
    propose(page, "BlockImpact")
    apply(page)
    edit(page, "import_rows")
    field(page, "profile").select_option("generic")
    fill(
        page,
        raw="id,time,endpoint,app,ip,domain,result,count\nX1,2026-12-01T12:00:00Z,ERP-01,Invoices,192.0.2.15,outside.invalid,allowed,3",
    )
    propose(page, "BlockImpact")
    apply(page)
    changed = snapshot(page)["workspace"]["studies"]["BlockImpact"]
    assert changed["imports"]["connections"]["rows"] == 1
    assert changed["packet"]["case"]["review_days"] == 3
    choose(page, "SightImpact")
    page.locator('[data-cross-rule="QR-login"]').click()
    assert "QR-login" in page.locator(".workspace").inner_text()
    stage(page, "analyses")
    choose(page, "SightImpact")
    edit(page, "plan")
    field(page, "source").select_option("Identity")
    fill(page, days="90", sample="100")
    propose(page, "SightImpact")
    apply(page)
    stage(page, "reports")
    data = json.loads(download(page, '[data-analysis-export="SightImpact-findings"]'))
    assert data["scenario"]["lost"] == 0
    stage(page, "analyses")
    choose(page, "QueueTwin")
    edit(page, "capacity")
    fill(page, l1="1", l2="0", minutes="10", l2_minutes="5", horizon="30", sla="20")
    field(page, "severity").select_option("high")
    propose(page, "QueueTwin")
    apply(page)
    edit(page, "plan")
    fill(page, l1="1", l2="1")
    propose(page, "QueueTwin")
    apply(page)
    current = snapshot(page)["workspace"]
    qt = current["studies"]["QueueTwin"]
    assert qt["origin"] == "runs"
    assert [a["rule"] for a in qt["packet"]["case"]["alerts"]] == ["SP-forward"] * 2
    assert qt["packet"]["case"]["scenario"]["staffing"]["Window"]["l2"] == 1
    choose(page, "SecondLook")
    edit(page, "practice")
    field(page, "cue").select_option("automation")
    propose(page, "SecondLook")
    apply(page)
    for choice in ("investigate", "close"):
        edit(page, "respond")
        assert ("Simulated cue" in page.locator("dialog").inner_text()) == (choice == "close")
        assert field(page, "cites").count() == 3
        field(page, "cites").first.check()
        fill(page, confidence="60", reason="Review the other observations before drawing a conclusion.")
        field(page, "choice").select_option(choice)
        propose(page, "SecondLook")
        if choice == "investigate":
            assert "Simulated cue" not in page.locator("dialog").inner_text()
        apply(page)
    assert "New close decisions" in page.locator(".study-details").inner_text()
    updated = snapshot(page)["workspace"]
    assert all(updated[k] == current[k] for k in PRIMARY.values())
    assert not page.locator("[data-edit=handover]").count()
    # Save native inputs and scoped stages, including attached file origins and derived sources.
    files = collect(page)
    combine(page, files)
    assert snapshot(page)["workspace"] == updated
    stage(page, "analyses")
    choose(page, "ExposureLedger")
    # Different SIEMs can supply independent tables in the same analysis.
    mail = updated["studies"]["ExposureLedger"]["packet"]["case"]
    for table, profile, column in [
        ("messages", "opensearch", "@timestamp"),
        ("traces", "wazuh", "timestamp"),
    ]:
        rows = mail[table]
        for row in rows:
            row[column] = row.pop("time")
        hits = {"total": {"value": len(rows), "relation": "eq"}, "hits": [{"_source": r} for r in rows]}
        edit(page, "import_rows")
        field(page, "tableKey").select_option(table)
        field(page, "profile").select_option(profile)
        field(page, "rawfile").set_input_files(payload(table, json.dumps({"hits": hits}).encode()))
        propose(page, "ExposureLedger")
        apply(page)
    assert "OpenSearch / Wazuh" in page.locator(".study-details .references").inner_text()
    assert "T01" in page.locator("[data-message=M02]").inner_text()
    edit(page, "handover")
    checks = field(page, "follow")
    assert checks.count() == 4
    assert page.locator("[name=follow]:checked").input_value() == "ExposureLedger"
    page.locator("[name=follow][value=BlockImpact]").check()
    fill(
        page,
        owner="Gold",
        at="2026-12-01T21:00:00Z",
        due="2026-12-02T03:00:00Z",
        note="Verify delivery and service scope.",
    )
    field(page, "confirmed").check()
    preview(page)
    assert page.locator(".preview-task").count() == 6
    apply(page)
    state(page, "accept")
    work = snapshot(page)["workspace"]["shift"]["commitments"]
    assert {r["detail"].split(" / ")[0] for r in work if r["kind"] == "concern"} == {
        "ExposureLedger",
        "BlockImpact",
    }
    stage(page, "analyses")
    choose(page, "BlockImpact")
    edit(page, "attach")
    field(page, "native").select_option("BlockImpact")
    raw = json.dumps(before["workspace"]["studies"]["BlockImpact"]["packet"]["case"]).encode()
    field(page, "studies").set_input_files(payload("native", raw))
    fill(page, investigation_id="OTHER")
    field(page, "confirmed").check()
    page.locator("[data-preview]").click()
    page.locator("dialog [role=alert]").wait_for()
    assert not page.locator("[data-apply]").count()
    fill(page, investigation_id="LAB-008")
    preview(page)
    apply(page)
    stage(page, "shift")
    page.get_by_text("Earlier input version", exact=True).wait_for()
    assert snapshot(page)["workspace"]["shift"]["commitments"] == work
    stage(page, "queue")
    page.locator("[data-queue-samples]").click()
    page.get_by_label("Filter analysis").select_option("ExposureLedger")
    page.locator('[data-queue-row="LAB-008"]').wait_for()
    assert page.locator("[data-queue-row]").count() == 1


def exercise_analyses(browser, base, refresh=False):
    dest = Path("samples" if refresh else "tmp") / "workflow"
    dest.mkdir(parents=True, exist_ok=True)
    page = browser.new_page(viewport={"width": 1360, "height": 940}, reduced_motion="reduce")
    page.set_default_timeout(9000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def local(route):
        if route.request.url.startswith(base + "/"):
            route.continue_()
        else:
            errors.append("External request")
            route.abort()

    page.route("http**/*", local)
    page.on(
        "response",
        lambda r: (
            errors.append(str(r.status) + " " + r.url) if r.status >= 400 and r.status != 422 else None
        ),
    )
    try:
        page.goto(base + "/workflow", wait_until="networkidle")
        state(page, "evidence")
        assert page.locator("[data-analysis-row]").count() == 5
        page.screenshot(path=str(dest / "eight-overview.png"), full_page=True)
        stage(page, "reports")
        if page.get_by_label("Local AI").count():
            assert not page.get_by_label("Local AI").is_checked()
        for lang in ("en", "zh-HK"):
            page.get_by_label("Report language").select_option(lang)
            for kind in ("html", "pdf"):
                raw = download(page, f"[data-download={kind}]")
                if kind == "html":
                    doc = raw.decode()
                    assert doc.count("<article>") == 6 and f'lang="{lang}"' in doc
                    assert all(name in doc for name in (*PRIMARY, *STUDIES))
                    assert "elastic" in doc.lower()
                    assert not any(
                        k in doc
                        for k in (
                            "LAB-008",
                            "blue-lab",
                            "finance@",
                            "outside.invalid",
                            "QR-login",
                            "ES-login",
                            "<script",
                        )
                    )
                else:
                    assert raw.startswith(b"%PDF-") and b"%%EOF" in raw[-1024:]
                (dest / f"eight-{lang}.{kind}").write_bytes(raw)
        stage(page, "analyses")
        choose(page, "ExposureLedger")
        page.screenshot(path=str(dest / "eight-mail.png"), full_page=True)
        for lang in ("en", "zh-HK"):
            if lang == "zh-HK":
                page.locator(".language").click()
                page.get_by_label("Time zone").select_option("HKT")
            for width in (320, 390, 768, 1280):
                page.set_viewport_size({"width": width, "height": 880})
                for name in STUDIES:
                    choose(page, name)
                    if name == "ExposureLedger" and width == 390 and lang == "zh-HK":
                        page.screenshot(path=str(dest / "eight-mobile.png"), full_page=True)
                        cells = page.locator("[data-message=M02] td")
                        assert cells.evaluate_all(
                            "xs=>xs.every(x=>x.getBoundingClientRect().right<=innerWidth)"
                        )
                        assert "T01" in cells.last.inner_text()
        page.locator(".language").click()
        page.get_by_label("Time zone").select_option("UTC")
        stage(page, "overview")
        explore(page)
        assert not errors, errors
    finally:
        page.close()
    print(
        "Eight-tool checks OK · cross-links, input preview, scenarios, training, stage round trip, handover, queue, bilingual reports"
    )
