"""Browser contract for the synthetic interview, including the downloaded no-server copy."""

import json
from pathlib import Path
from urllib.parse import urlsplit

from workflow.interview import PORTABLE
from workflow_smoke import apply, download, edit, fill, fit, preview, stage

TOOLS = (
    "MissedSignal",
    "ClosureLens",
    "ExposureLedger",
    "BlockImpact",
    "SightImpact",
    "QueueTwin",
    "SecondLook",
    "ShiftTrace",
)


def select(page, name, index):
    button = page.locator(f'[data-switch="{name}"] button').nth(index)
    button.click()
    assert button.get_attribute("aria-pressed") == "true"


def step(page, i):
    page.locator(f'[data-step="{i}"]').wait_for()
    if i < len(TOOLS):
        assert TOOLS[i] in page.title()
    fit(page)


def open_original(page, tool, selector, expected):
    with page.context.expect_page() as event:
        page.locator("[data-inspect]").click()
    original = event.value
    try:
        original.wait_for_load_state("networkidle")
        assert original.locator("[data-case]").inner_text() == "LAB-008"
        assert original.evaluate("window.opener === null")
        assert original.locator('[data-view][aria-current="page"]').get_attribute("data-view") == tool
        assert expected in original.locator(selector).inner_text()
    finally:
        original.close()


def controls(page):
    page.locator("[data-timer]").click()
    page.clock.fast_forward(2700)
    assert page.locator("[role=timer]").inner_text().startswith("03:")
    page.locator("[data-timer]").click()
    paused = page.locator("[role=timer]").inner_text()
    page.clock.fast_forward(7500)
    assert page.locator("[role=timer]").inner_text() == paused
    page.locator("[data-timer]").click()
    page.clock.fast_forward(245000)
    assert page.locator("[role=timer]").inner_text() == "00:00"
    step(page, 0)
    page.locator("[data-zero]").click()
    assert page.locator("[role=timer]").inner_text() == "04:00"
    opener = page.locator("[data-notes]")
    opener.focus()
    page.keyboard.press("Enter")
    page.locator("[data-dismiss]").click()
    assert opener.evaluate("e=>e===document.activeElement")
    page.keyboard.press("n")
    page.locator("dialog[open] details summary").click()
    assert page.locator("dialog details p").is_visible()
    page.keyboard.press("ArrowRight")
    step(page, 0)
    page.keyboard.press("Escape")
    page.locator("dialog").wait_for(state="detached")
    assert opener.evaluate("e=>e===document.activeElement")
    page.locator("[data-formats]").click()
    assert page.locator("dialog tbody tr").count() == 12
    assert "metadata.eventTimestamp" in page.locator("dialog tbody").inner_text()
    for name, field in (
        ("chronicle", "metadata.eventTimestamp"),
        ("elastic", "event.ingested"),
        ("wazuh", "timestamp"),
        ("custom", "indexed_at"),
    ):
        page.locator("[data-profile]").select_option(name)
        assert field in page.locator("[data-clock-map]").inner_text()
        assert "10:08 UTC" in page.locator("[data-clock-map]").inner_text()
    page.locator(".mapping").focus()
    page.keyboard.press("End")
    step(page, 0)
    page.set_viewport_size(dict(width=320, height=640))
    page.locator("[data-profile]").select_option("chronicle")
    assert "metadata.ingestedTimestamp" in page.locator("[data-clock-map]").inner_text()
    assert "0 → 1" in page.locator("[data-clock-map]").inner_text()
    assert page.locator("dialog").evaluate("n=>n.scrollWidth<=n.clientWidth+1")
    page.set_viewport_size(dict(width=1366, height=768))
    page.locator("[data-dismiss]").click()
    if page.locator("[data-fullscreen]").is_visible():
        # Check the browser's native selector. The portable CSP disallows string evaluation.
        fullscreen = page.locator("html:fullscreen")
        page.locator("[data-fullscreen]").click()
        fullscreen.wait_for(state="attached")
        page.get_by_role("button", name="Exit full screen", exact=True).wait_for()
        page.locator("[data-fullscreen]").click()
        fullscreen.wait_for(state="detached")
        page.get_by_role("button", name="Full screen", exact=True).wait_for()


def walkthrough(page, dest, hosted):
    step(page, 0)
    assert page.locator("[data-back]").is_disabled()
    assert page.locator("[data-switch=siem] button").all_inner_texts() == [
        "QRadar",
        "Sentinel",
        "Splunk",
        "Elastic",
    ]
    assert page.locator("[data-matches]").inner_text() == "0"
    assert page.locator("[data-recorded]").inner_text() == "0"
    select(page, "window", 1)
    assert page.locator("[data-matches]").inner_text() == "1"
    assert page.locator("[data-recorded]").inner_text() == "0"
    for i, event, ref in [(1, "V1", "E0"), (2, "T01", "E1"), (3, "AR-11", "E3"), (0, "AR-11", "E2")]:
        select(page, "siem", i)
        assert event in page.locator(".trace-heading").inner_text()
        assert page.locator("[data-recorded]").inner_text() == ("2" if i == 2 else "0")
        assert page.locator("[data-unique]").inner_text() == ("2" if i == 2 else "1")
        if hosted and i == 1:
            open_original(page, "detection", ".strip [aria-pressed=true]", "AZ-mailbox")
        if i == 3:
            assert "ES-login" in page.locator(".trace-heading").inner_text()
            assert "@timestamp / event.ingested" in page.locator("[data-ecs]").inner_text()
            hour = "10" if hosted else "18"
            assert page.locator("[data-trace] time").all_inner_texts() == [
                f"{hour}:{minute}" for minute in ("01", "02", "04", "05", "10")
            ]
            select(page, "window", 0)
            assert page.locator("[data-matches]").inner_text() == "1"
            assert page.locator("[data-unique]").inner_text() == "1"
            select(page, "window", 1)
            assert page.locator("[data-matches]").inner_text() == "2"
            assert page.locator("[data-unique]").inner_text() == "1"
            assert page.locator("[data-recorded]").inner_text() == "0"
            if hosted:
                page.mouse.move(0, 0)
                page.screenshot(path=str(dest / "interview.png"), animations="disabled")
                open_original(page, "detection", ".strip [aria-pressed=true]", "ES-login")
            page.locator("[data-formats]").click()
            assert page.locator("[data-profile]").input_value() == "elastic"
            assert "QR-login" in page.locator("dialog").inner_text()
            selected = page.locator(".mapping tr.reference")
            assert selected.is_visible() and selected.locator("th").inner_text() == "Elastic"
            assert selected.locator("td").last.inner_text() == "0 → 1"
            page.locator("[data-dismiss]").click()
            assert page.locator("[data-matches]").inner_text() == "2"
        page.keyboard.press("ArrowRight")
        step(page, 1)
        assert ref in page.locator(".trace-heading").inner_text()
        if hosted and i in (2, 3):
            open_original(page, "review", "details.receipt.chosen[open]", ref)
        select(page, "cutoff", 0)
        assert "E2 + E3" not in page.locator(".finding").inner_text()
        assert page.locator("progress").get_attribute("value") == "20"
        before = page.locator("[data-verdict]").inner_text()
        select(page, "cutoff", 1)
        assert page.locator("progress").get_attribute("value") == "53.3"
        assert (page.locator("[data-verdict]").inner_text() == before) == (i == 2)
        if i in (0, 3):
            assert "E2 + E3" in page.locator(".finding").inner_text()
            assert "0 / 1" in page.locator(".receipt").inner_text()
        if i:
            page.keyboard.press("ArrowLeft")
            step(page, 0)
    page.locator("[data-next]").click()
    step(page, 2)
    assert "T01" in page.locator("[data-mail]").inner_text()
    select(page, "delivery", 1)
    assert "T03" in page.locator("[data-mail]").inner_text()
    assert "E1" in page.locator("[data-mail] .warn").inner_text()
    if hosted:
        open_original(page, "analyses", "[data-active-study=ExposureLedger]", "M06")
    page.locator("[data-next]").click()
    step(page, 3)
    indicator = page.locator("[data-indicator]").inner_text()
    select(page, "validity", 1)
    assert page.locator("[data-indicator]").inner_text() != indicator
    page.locator("[data-owner]").uncheck()
    page.locator("[data-next]").click()
    step(page, 4)
    for i, coverage, cost in [(0, "6 / 11", "29.88"), (2, "11 / 11", "0.00"), (1, "11 / 11", "21.60")]:
        select(page, "retention", i)
        assert page.locator("[data-coverage]").inner_text() == coverage
        assert page.locator("[data-savings]").inner_text() == "HK$" + cost
    page.locator("[data-next]").click()
    step(page, 5)
    for i, backlog in [(0, "2"), (1, "0"), (2, "27")]:
        select(page, "staff", i)
        assert page.locator("[data-backlog]").inner_text() == backlog
    page.locator("[data-next]").click()
    step(page, 6)
    assert not page.locator("[data-cue]").count()
    page.locator("[data-decision=investigate]").click()
    assert not page.locator("[data-cue]").count()
    page.locator("[data-reveal]").click()
    page.locator("[data-cue]").wait_for()
    page.locator("[data-decision=close]").click()
    page.locator("[data-second]").wait_for()
    assert page.locator("[data-pair]").inner_text().startswith(("Moved toward", "選擇變得"))
    page.locator("[data-retry]").click()
    assert not page.locator("[data-cue]").count()
    page.locator("[data-next]").click()
    step(page, 7)
    for count in (5, 6):
        assert page.locator("[data-owner]").is_checked() == (count == 6)
        assert page.locator("[data-current-owner]").inner_text() == "Blue"
        for phase in range(3):
            page.locator(f'[data-transition="{phase}"]').click()
            assert page.locator("[data-current-owner]").inner_text() == "Gold"
            assert page.locator("[data-open]").inner_text() == str(count - (phase == 2))
            assert page.locator(".gates li").count() == 4
            assert page.locator("[data-owner]").is_disabled()
        if count == 5:
            page.locator("[data-reset-transfer]").click()
            page.locator("[data-owner]").check()
    page.locator("[data-next]").click()
    step(page, 8)
    assert "Gold" in page.locator(".summary").inner_text()
    assert (
        "8 / 8" in page.locator(".eyebrow").inner_text()
        or "8 of 8" in page.locator(".eyebrow").inner_text().lower()
    )
    page.locator("[data-back]").click()
    assert page.locator("[data-open]").inner_text() == "5"
    page.keyboard.press("End")
    step(page, 8)


def restart(page):
    page.locator("[data-next]").click()
    page.keyboard.press("Escape")
    step(page, 8)
    page.locator("[data-restart]").click()
    page.locator("[data-confirm-restart]").click()
    step(page, 0)
    assert page.locator("[data-matches]").inner_text() == "0"
    assert page.locator("nav [data-visited=true]").count() == 1
    page.keyboard.press("End")
    step(page, 8)
    assert "Blue" in page.locator(".summary").inner_text()
    page.keyboard.press("Home")
    step(page, 0)


def layouts(page):
    for width, height in [(1366, 768), (1280, 720), (768, 1024), (390, 844), (375, 667), (320, 640)]:
        page.set_viewport_size(dict(width=width, height=height))
        for i in range(9):
            if width >= 1000:
                page.locator(f'[data-chapter="{i}"]').click()
            else:
                page.locator("[data-jump]").select_option(str(i))
            step(page, i)
            if i == 0:
                select(page, "siem", 3)
                select(page, "window", 1)
                fit(page)
                assert page.locator("[data-switch=siem] button").evaluate_all(
                    "xs=>xs.every(n=>n.getBoundingClientRect().right<=innerWidth && n.scrollWidth<=n.clientWidth+1)"
                )
            if i == 8:
                assert page.locator("[data-report=html]").inner_text().strip() in ("Export HTML", "匯出 HTML")
                if width in (320, 375):
                    reset = page.locator(".mobile-nav .advance")
                    assert reset.is_visible() and reset.evaluate("e=>e.getBoundingClientRect().bottom<=innerHeight")
                    reset.click()
                    page.locator("[data-confirm-restart]").wait_for()
                    page.keyboard.press("Escape")
                    page.locator("dialog").wait_for(state="detached")
                    assert reset.evaluate("e=>e===document.activeElement")
                    step(page, 8)
            if i == 0 and width in (320, 375):
                shortcut = page.locator(".mobile-nav .advance")
                assert shortcut.is_visible() and shortcut.evaluate("n=>n.getBoundingClientRect().bottom<=innerHeight")
                shortcut.click()
                step(page, 1)
                label = page.locator("[data-back]").inner_text()
                assert label in ("Back", "上一步")
                page.get_by_role("button", name=label, exact=True).click()
                step(page, 0)
            if width >= 1000:
                assert page.locator("[data-next]").evaluate(
                    "n=>n.getBoundingClientRect().bottom <= innerHeight"
                ), (width, i)
            page.locator("[data-notes]").click()
            page.locator("dialog[open] .script").wait_for()
            assert page.locator("dialog[open]").evaluate("n=>n.scrollWidth <= n.clientWidth + 1")
            page.keyboard.press("Escape")
            page.locator("dialog").wait_for(state="detached")
    page.set_viewport_size(dict(width=1366, height=768))


def exercise_interview(browser, base, refresh=False):
    dest = Path("samples" if refresh else "tmp") / "workflow"
    dest.mkdir(parents=True, exist_ok=True)
    errors, posts = [], []
    live = browser.new_context(reduced_motion="reduce", viewport={"width": 1366, "height": 768})
    offline = browser.new_context(
        reduced_motion="reduce",
        offline=True,
        service_workers="block",
        viewport={"width": 1366, "height": 768},
    )

    def observe(ctx):
        def request(req):
            if urlsplit(req.url).scheme in ("http", "https", "ws", "wss") and (
                ctx == offline or not req.url.startswith(base + "/")
            ):
                errors.append("Unexpected network request")
            if req.method == "POST" and "/interview/" in req.url:
                posts.append(req.post_data_json)

        ctx.set_default_timeout(8000)
        ctx.on("request", request)
        ctx.on("weberror", lambda e: errors.append(str(e.error)))
        ctx.on("console", lambda msg: errors.append(msg.text[:150]) if msg.type == "error" else None)

    try:
        observe(live)
        observe(offline)
        main = live.new_page()
        main.goto(base + "/workflow?case=02-mixed", wait_until="networkidle")
        stage(main, "detection")
        edit(main, "trial")
        fill(main, minutes="15")
        preview(main)
        apply(main)
        main.locator("[data-snapshot] i").wait_for()
        zone = main.get_by_label("Time zone")
        zone.select_option("HKT")
        zone.evaluate("select => select.add(new Option('Other', 'other&extra=demo'))")
        zone.select_option("other&extra=demo")
        assert main.locator("[data-interview]").get_attribute("href") == "/workflow/interview?lang=en&zone=UTC"
        assert zone.input_value() == "UTC"
        main.locator(".language").click()
        zone.select_option("HKT")
        with live.expect_page() as opened:
            main.locator("[data-interview]").click()
        demo = opened.value
        demo.wait_for_load_state("networkidle")
        assert demo.url == base + "/workflow/interview?lang=zh-HK&zone=HKT"
        assert demo.evaluate("window.opener === null")
        assert demo.locator("html").get_attribute("lang") == "zh-HK"
        assert "18:08" in demo.locator("[data-trace]").inner_text()
        demo.locator("[data-language]").click()
        demo.locator("[data-zone]").click()
        assert "10:08" in demo.locator("[data-trace]").inner_text()
        with demo.expect_download() as event:
            demo.locator("[data-portable]:visible").click()
        assert event.value.suggested_filename == PORTABLE.name
        # On Windows the completed Edge download may briefly still be locked for reading.
        # Wait for that same file, never trigger a second download or accept a partial result.
        path = event.value.path()
        for delay in (60, 120, 240, 480, 960, 1920, 0):
            try:
                assert path.read_bytes() == PORTABLE.read_bytes()
                break
            except PermissionError:
                if not delay:
                    raise
                demo.wait_for_timeout(delay)
        package = Path("tmp/interview-browser").resolve() / PORTABLE.name
        package.parent.mkdir(parents=True, exist_ok=True)
        event.value.save_as(package)
        assert package.read_bytes() == PORTABLE.read_bytes()
        walkthrough(demo, dest, True)
        assert not posts
        reports = {}
        for language, zone in [("en", "UTC"), ("zh-HK", "HKT")]:
            if language == "zh-HK":
                demo.locator("[data-language]").click()
                demo.locator("[data-zone]").click()
            for kind in ("html", "pdf"):
                data = download(demo, f"[data-report={kind}]")
                assert posts[-1] == dict(
                    stage="both-proof",
                    options=dict(language=language, zone=zone, masked=True, local_ai=False),
                )
                if kind == "html":
                    reports[language] = data
                    assert data.count(b"<article>") == 6 and zone.encode() in data
                    assert b"LAB-008" not in data and b"TRACE-REVIEW" not in data
                    assert b"elastic" in data.lower() and b"ES-login" not in data
                else:
                    assert data.startswith(b"%PDF-") and b"%%EOF" in data[-1024:] and len(data) > 10000
                    Path(f"tmp/interview-{language}.pdf").write_bytes(data)
        restart(demo)
        assert demo.locator("[data-zone]").inner_text() == "HKT"
        assert demo.locator("html").get_attribute("lang") == "zh-HK"
        demo.close()
        assert main.locator("[data-snapshot] i").is_visible()
        original = json.loads(download(main, "[data-snapshot]"))
        assert original["workspace"]["detection"]["case_id"] == "LAB-015"
        assert original["workspace"]["detection"]["trial"] == 15
        assert len(original["history"]) == 1
        main.close()

        local = offline.new_page()
        local.clock.install()
        local.goto(package.as_uri(), wait_until="networkidle")
        assert not local.locator("[data-inspect],[data-demo-graph],[data-portable],[data-ai],[data-report=pdf]").count()
        controls(local)
        local.locator("[data-language]").click()
        local.locator("[data-zone]").click()
        walkthrough(local, dest, False)
        for language in ("zh-HK", "en"):
            if language == "en":
                local.locator("[data-language]").click()
                local.locator("[data-zone]").click()
            assert not local.locator("[data-ai],[data-report=pdf]").count()
            assert download(local, "[data-report=html]") == reports[language]
        restart(local)
        layouts(local)
        local.locator("[data-language]").click()
        layouts(local)
        local.keyboard.press("n")
        local.locator("[data-print]").wait_for()
        cues = local.pdf(
            path=str(dest / "Interview-Cues.pdf"), prefer_css_page_size=True, print_background=True
        )
        assert cues.startswith(b"%PDF-") and len(cues) > 10000
        assert not errors, errors
        assert len(posts) == 4
    finally:
        live.close()
        offline.close()
    print(
        "Interview demo OK · 8 tools · 4 SIEM histories · 12 profiles · isolated case · both languages · offline parity · 2 handover branches"
    )
