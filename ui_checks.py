"""Exercise the actual case linkage, time travel, import and sign-off controls."""

import json


def check(page, exported, dest):
    assert exported["changes"] == ["C0 · SUPPORTED → CONTRADICTED"]
    page.get_by_text("Evidence trail", exact=True).click()
    trace = page.locator("[data-evidence-trail]")
    for phrase in ("EV-01", "E2", "18:01:00",
                   "Recorded facts", "Assessment", "Evidence still needed"):
        assert phrase in trace.inner_text(), phrase
    page.locator(".locale").click()
    page.get_by_text("證據脈絡", exact=True).wait_for()
    for phrase in ("紀錄事實", "覆核判斷", "待補證據"):
        assert phrase in trace.inner_text(), phrase
    page.locator(".locale").click()
    page.get_by_text("Replay original review", exact=True).click()
    assert not trace.count()
    page.get_by_text("Ready for human review", exact=True).wait_for()
    page.get_by_text("Include later evidence", exact=True).click()
    page.locator("em.bad").first.wait_for()
    page.get_by_text("Link paired sample", exact=True).click()
    page.get_by_text("EV-01 → E2", exact=True).wait_for()
    page.get_by_text("Detach", exact=True).click()
    page.get_by_label("Attach MissedSignal report").set_input_files(
        {
            "name": "context.json",
            "mimeType": "application/json",
            "buffer": json.dumps(
                dict(case_id="LAB-001", tool="MissedSignal", version=1, runs=[{"result": "LATE_ARRIVAL"}])
            ).encode(),
        }
    )
    page.get_by_text("Detection context", exact=False).first.wait_for()
    page.get_by_text("Team quality review").click()
    page.get_by_text("Review six samples").click()
    page.locator(".team").first.wait_for()
    for lang, label in [("en", "Team report"), ("zh-HK", "團隊報告")]:
        for fmt in ("html", "pdf"):
            with page.expect_download(timeout=35000) as item:
                page.get_by_role("button", name=f"{label} · {lang} · {fmt.upper()}").click()
            data = item.value.path().read_bytes()
            if fmt == "html":
                text = data.decode()
                assert "LAB-001" not in text and "EV-01" not in text and "<script" not in text
                assert ("Team investigation quality" if lang == "en" else "團隊調查質量覆核") in text
                assert "83.3%" in text and 'lang="' + lang + '"' in text
            else:
                assert data.startswith(b"%PDF-") and b"%%EOF" in data[-1024:] and len(data) > 10000
            (dest / f"ClosureLens-team-{lang}.{fmt}").write_bytes(data)
        page.locator(".locale").click()
    page.wait_for_selector('html[lang="en"]')
    print("Team review checks OK in both languages, 4 additional downloads")
    page.get_by_label("Scenario", exact=True).select_option("06 Control")
    page.get_by_text("Record an independent review").click()
    page.get_by_label("Investigator", exact=True).fill("\u200b")
    assert page.get_by_text("Set investigator").is_disabled()
    page.get_by_label("Investigator", exact=True).fill("Reviewer A")
    page.get_by_text("Set investigator").click()
    page.get_by_text("Record an independent review").click()
    page.get_by_label("Reviewer", exact=True).fill("Reviewer A")
    page.get_by_label("Rationale", exact=True).fill("Verified synthetic source coverage")
    assert page.get_by_text("Record approval").is_disabled()
    page.get_by_label("Reviewer", exact=True).fill("Ｒｅｖｉｅｗｅｒ  Ａ")
    assert page.get_by_text("Record approval").is_disabled()
    page.get_by_label("Reviewer", exact=True).fill("Reviewer B")
    page.get_by_text("Record approval").click()
    page.get_by_text("Approval recorded", exact=False).first.wait_for()
    page.locator('[data-tab="imports"]').click()
    page.get_by_label("Profile", exact=True).select_option("splunk")
    page.get_by_label("Export rows").fill(
        '{"results":[{"id":"EV3","_time":"2026-12-01T10:01:10Z","action":"success"}]}'
    )
    page.get_by_text("Preview import").click()
    page.get_by_text("Apply import").click()
    page.get_by_text("renew review", exact=False).first.wait_for()
    page.get_by_text("Record an independent review").click()
    page.get_by_label("Reviewer", exact=True).fill("Reviewer B")
    page.get_by_label("Rationale", exact=True).fill("Resolve contradiction")
    assert page.get_by_text("Record approval").is_disabled()
    page.get_by_text("Return for evidence", exact=True).click()
    page.get_by_text("Returned for evidence", exact=False).first.wait_for()
    page.get_by_label("Scenario", exact=True).select_option("01 Late evidence")
    page.locator('[data-tab="edit"]').click()
    editor = page.get_by_label("Case JSON", exact=True)
    pending = json.loads(editor.input_value())
    pending.update(investigator="Analyst A", as_of=pending["reviewed"])
    editor.fill(json.dumps(pending))
    page.locator(".editor .primary").click()
    page.get_by_text("Advance the cutoff", exact=False).first.wait_for()
    page.get_by_text("Record an independent review").click()
    page.get_by_label("Reviewer", exact=True).fill("Reviewer B")
    page.get_by_label("Rationale", exact=True).fill("Still waiting for the receipt")
    assert page.get_by_text("Record approval").is_disabled()
    assert page.get_by_text("Return for evidence", exact=True).is_enabled()
    # Complete source, incomplete citation. Only one half was cited.
    page.locator('[data-tab="edit"]').click()
    first = pending["evidence"][0]
    split = "2026-12-01T10:02:00Z"
    pending["evidence"][-1] = dict(first, start=split, id="suffix")
    first["end"] = split
    editor.fill(json.dumps(pending))
    page.locator(".editor .primary").click()
    page.get_by_text("Evidence trail", exact=True).click()
    trace.get_by_text("No complete citation", exact=False).wait_for()
    assert "18:02:00" in trace.inner_text()
    page.locator(".locale").click()
    trace.get_by_text("欠缺完整引用", exact=False).wait_for()
    page.locator(".locale").click()
