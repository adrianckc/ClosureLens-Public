"""Drive the live graph, native tools and read-only export through a local browser."""

from pathlib import Path

from workflow.api import example
from workflow.core import pack
from workflow_smoke import apply, download, field, fit, pick, preview, stage


def geometry(page):
    fit(page)
    assert page.locator("[data-node]").evaluate_all(
        """buttons => {
          const boxes = buttons.map(button => button.getBoundingClientRect())
          return boxes.length > 0 && boxes.every((a,i) => a.width >= 44 && a.height >= 44 &&
            boxes.slice(i+1).every(b => a.right <= b.left || b.right <= a.left ||
              a.bottom <= b.top || b.bottom <= a.top))
        }"""
    ), page.viewport_size


def many_events(page):
    case = example("05-soc")
    case.review["evidence"][0]["events"].extend(
        dict(id=f"EXTRA-{n}", action="forward", time=f"2026-12-01T12:{n:02}:00Z") for n in range(7)
    )
    doc = pack(case)[0].encode()
    page.locator("[data-intake]").click()
    field(page, "document").set_input_files(
        {"name": "exercise.json", "mimeType": "application/json", "buffer": doc}
    )
    preview(page)
    apply(page)
    stage(page, "graph")
    assert "1–4 / 10" in page.locator(".graph-page").inner_text()
    page.locator("[data-page=next]").click()
    assert "5–8 / 10" in page.locator(".graph-page").inner_text()
    page.locator("[data-page=next]").click()
    assert page.locator("[data-page=next]").is_disabled()
    page.locator("[data-graph-search]").fill("EXTRA-6")
    assert page.locator("[data-graph-detail=event-9]").is_visible()
    page.locator('[data-time-jump="2"]').click()
    assert "1–4 / 10" in page.locator(".graph-page").inner_text()
    assert page.locator("[data-graph-detail=event-2]").is_visible()
    assert download(page, "[data-snapshot]") == doc


def exercise_graph(browser, base, refresh=False):
    dest = Path("samples" if refresh else "tmp") / "workflow"
    dest.mkdir(parents=True, exist_ok=True)
    context = browser.new_context(viewport={"width": 1440, "height": 980}, reduced_motion="reduce")
    context.set_default_timeout(7500)
    errors = []
    context.on("page", lambda p: p.on("pageerror", lambda e: errors.append(str(e))))
    context.on("response", lambda r: errors.append(str(r.status)) if r.status >= 400 else None)
    context.on(
        "request",
        lambda r: errors.append("Unexpected external request")
        if r.url.startswith("http") and not r.url.startswith(base + "/") else None,
    )
    page = context.new_page()
    at = page.locator
    try:
        page.goto(base + "/workflow?case=05-soc&tab=graph")
        at("[data-graph]").wait_for()
        assert at("[data-node]").count() == 9
        assert at("[data-link=receipt]").count() == 4
        assert at("[data-link=delivery]").count() == 1
        assert at("[data-graph-detail=event-2] [data-graph-ref]").count() == 2
        assert "14 min" in at('[data-timing="840"]').inner_text()
        assert "09:47" in at('[data-time-jump="1"]').inner_text()
        geometry(page)
        page.screenshot(path=dest / "graph-en.png", full_page=True)
        original = download(page, "[data-snapshot]")
        at("[data-node=event-2]").press("ArrowUp")
        assert at("[data-graph-detail=event-1]").is_visible()
        at("[data-node=event-1]").press("ArrowLeft")
        assert at("[data-node=source-splunk]").evaluate("b => b === document.activeElement")
        at('[data-time-jump="2"]').click()
        at("[data-graph-profile]").select_option("elastic")
        assert at("[data-link=receipt]").count() == 1
        assert at('[data-node^="source-"]').count() == 1
        assert at("[data-graph-ref]").count() == 2
        at("[data-graph-search]").fill("ar-11")
        assert at("[data-node=event-2]").is_visible()
        at("[data-graph-search]").fill("<b>unknown</b>")
        assert at(".graph-empty").is_visible() and not at("[data-node]").count()
        at("[data-graph-clear]").click()
        at("[data-graph-search]").fill("outside.invalid")
        assert at("[data-node=event-1]").is_visible()
        at("[data-node=domain]").click()
        assert "M06" in at('[data-graph-unpaired="1"]').inner_text()
        assert at(".asset-pair").count() == 2
        at("[data-graph-clear]").click()
        size = at("[data-node=event-1]").bounding_box()["height"]
        for _ in range(2):
            at("[data-zoom=plus]").click()
        assert at("[data-zoom=plus]").is_disabled()
        assert at("[data-zoom=reset]").inner_text() == "150%"
        assert at("[data-node=event-1]").bounding_box()["height"] >= size * 1.45
        geometry(page)
        at("[data-zoom=reset]").click()
        at("[data-graph-list]").click()
        assert "Evidence receipt" in at(".reading").inner_text()
        at("[data-graph-list]").click()
        at("[data-graph-expand]").click()
        assert not at(".mast").is_visible()
        assert at("[data-graph-expand]").get_attribute("aria-pressed") == "true"
        page.keyboard.press("Escape")
        assert at(".mast").is_visible()
        at('[data-time-jump="2"]').click()
        at('[data-graph-ref="3"]').click()
        assert "E3" in at(".receipt.chosen[open] summary").inner_text()
        stage(page, "graph")
        at('[data-graph-replay="0"]').click()
        assert "QR-login" in at('[aria-label="Rules"] [aria-pressed=true]').inner_text()
        stage(page, "overview")
        at("[data-open-graph]").click()
        at("[data-layer=tools]").click()
        assert at("[data-node]").count() == 8
        assert at("[data-link=practice]").count() == 1
        assert at("[data-link=scenario]").count() == 1
        at("[data-node=ExposureLedger]").click()
        page.screenshot(path=dest / "graph-tools.png", full_page=True)
        tools = {"MissedSignal": "detection", "ClosureLens": "review", "ShiftTrace": "shift"}
        for name in [*tools, "ExposureLedger", "BlockImpact", "SightImpact", "QueueTwin", "SecondLook"]:
            at("[data-layer=tools]").click()
            at(f"[data-node={name}]").click()
            at(f"[data-open-tool={name}]").click()
            target = tools.get(name, "analyses")
            assert at(f"[data-view={target}][aria-current=page]").is_visible()
            if target == "analyses":
                assert at(f"[data-active-study={name}]").is_visible()
            stage(page, "graph")
        assert download(page, "[data-snapshot]") == original
        at("[data-graph-report]").click()
        report = download(page, "[data-download=html]").decode()
        assert "Investigation graph" in report and "outside.invalid" not in report
        stage(page, "graph")
        for language in ("en", "zh-HK"):
            if language == "zh-HK":
                at(".language").click()
                page.get_by_label("Time zone").select_option("HKT")
                assert "17:47" in at('[data-time-jump="1"]').inner_text()
                assert "18:01" in at('[data-time-jump="2"]').inner_text()
                assert "14 分鐘" in at("[data-timing]").inner_text()
                at("[data-node=domain]").click()
                page.screenshot(path=dest / "graph-zh-HK.png", full_page=True)
            for width in (320, 390, 768, 1024, 1440):
                page.set_viewport_size(dict(width=width, height=980))
                for layer in ("tools", "events"):
                    at(f"[data-layer={layer}]").click()
                    geometry(page)
                    if width == 320:
                        at("[data-zoom=plus]").click()
                        geometry(page)
                        at("[data-zoom=reset]").click()
                if width == 390 and language == "zh-HK":
                    page.screenshot(path=dest / "graph-mobile.png", full_page=True)
        many_events(page)
        pick(page, "03-clear")
        stage(page, "graph")
        assert at("[data-layer=tools]").get_attribute("aria-pressed") == "true"
        at("[data-node=ExposureLedger]").click()
        assert not at("[data-open-tool=ExposureLedger]").count()
        assert not at("[data-timing]").count()
        at("[data-layer=events]").click()
        assert at(".graph-empty").is_visible()
        page.goto(base + "/workflow/interview?lang=zh-HK&zone=HKT")
        with context.expect_page() as opened:
            at("[data-demo-graph]").click()
        graph = opened.value
        graph.locator("[data-graph]").wait_for()
        assert "調查關聯圖" in graph.locator(".graph-top").inner_text()
        assert "17:47" in graph.locator("[data-timing]").inner_text()
        assert not errors, errors
    finally:
        context.close()
    print("Graph OK · eight tools, four profiles, two languages, five widths, keyboard, timing, snapshots")
