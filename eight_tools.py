"""Local integration test. Requires the seven sibling checkouts alongside ClosureLens."""

from contextlib import ExitStack
import json
import time

import httpx
from playwright.sync_api import sync_playwright

from analysis_smoke import PRIMARY, collect, combine, snapshot
from handover import local_server, fetch
from reporting import BROWSER
from stage_exchange import STUDIES
from stage_smoke import check_stage
from verify_engines import verify
from workflow_smoke import download, stage


def findings(page):
    stage(page, "reports")
    expected = {n: json.loads(download(page, f'[data-analysis-export="{n}-findings"]')) for n in STUDIES}
    for name, key in zip(PRIMARY, ("replay", "findings", "draft"), strict=True):
        expected[name] = json.loads(download(page, f"[data-export={key}]"))
    return expected


def reopen(page, roots, files, expected):
    packets = {}
    for name, file in files.items():
        root = roots[name]
        page.goto(root, wait_until="networkidle")
        page.locator(".metrics").first.wait_for()
        control = page.get_by_label(
            "Open case JSON" if name == "MissedSignal" else "Open case", exact=name != "MissedSignal"
        )
        with page.expect_response(lambda response: response.url == root + "/analyze") as event:
            control.set_input_files(file)
        assert event.value.ok, (name, event.value.status)
        page.wait_for_load_state("networkidle")
        output, _ = fetch(page, "↓ Export findings")
        assert output["tool"] == name
        assert (output["draft"] if name == "ShiftTrace" else output) == expected[name], name
        stage_file = check_stage(
            page, name, tenant="blue-lab", subject="finance@blue.example", investigation_id="LAB-008"
        )
        packet = json.loads(stage_file["buffer"])
        assert packet["case"] == json.loads(file["buffer"]), name
        packets[name] = stage_file
        print(f"PASS · {name} · {packet['case_id']} · standalone findings and scoped stage")
    return packets


def ready(http, root):
    for _ in range(100):
        try:
            if http.get(root + "/examples").raise_for_status().json()["ai"] is False:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    raise RuntimeError("Local test service did not become ready with AI off")


def compare_examples(http, roots):
    """Repeat the API comparison using every specialist app's own bundled cases."""
    headers = {"X-Local-Review": "1"}
    desk = roots["ClosureLens"] + "/workflow"
    base = http.get(desk + "/examples/05-soc").raise_for_status().json()
    workspace = json.loads(base["document"])["workspace"]
    primary = {key: json.dumps(workspace[key]) for key in PRIMARY.values()}
    scope = dict(tenant=workspace["tenant"], subject=workspace["review"]["subject"], confirmed=True)
    parent = workspace["detection"]["case_id"]
    total = 0

    def post(url, data):
        return http.post(url, json=data, headers=headers).raise_for_status()

    for name in STUDIES:
        root = roots[name]
        examples = http.get(root + "/examples").raise_for_status().json()["cases"]
        assert examples, name
        for label, case in examples.items():
            expected = post(root + "/analyze", case).json()
            request = dict(scope, document=json.dumps(case), investigation_id=parent)
            raw = post(root + "/workflow/stage", request).text
            combined = post(desk + "/start", dict(scope, **primary, studies=[raw])).json()
            study = combined["view"]["studies"][name]
            assert study["metrics"] == expected["metrics"], (name, label)
            current = {k: combined[k] for k in ("document", "revision")}
            actual = post(desk + f"/analyses/{name}/findings", current).json()
            assert actual == expected, (name, label)
            total += 1
    print(f"PASS · {total} specialist examples matched standalone findings through scoped exports")


def exercise():
    verify(siblings=True)
    with ExitStack() as stack:
        roots = {name: stack.enter_context(local_server(name)) for name in (*PRIMARY, *STUDIES)}
        with httpx.Client(trust_env=False, timeout=3) as http:
            for root in roots.values():
                ready(http, root)
            compare_examples(http, roots)
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(headless=True, channel=BROWSER)
        stack.callback(browser.close)
        page = browser.new_page(viewport={"width": 1380, "height": 920}, reduced_motion="reduce")
        page.set_default_timeout(12000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def guard(route):
            if any(route.request.url.startswith(url + "/") for url in roots.values()):
                route.continue_()
            else:
                errors.append("Unexpected external request")
                route.abort()

        page.route("http**/*", guard)
        dashboard = roots["ClosureLens"] + "/workflow"
        page.goto(dashboard, wait_until="networkidle")
        files = collect(page, kind="case")
        expected = findings(page)
        assert expected["ClosureLens"]["gates"] and expected["ExposureLedger"]["counts"]["confirmed"] == 2
        packets = reopen(page, roots, files, expected)
        # Start from a different case so the comparison cannot succeed on stale state.
        page.goto(dashboard + "?case=01-late", wait_until="networkidle")
        assert snapshot(page)["format"] == "soc-workflow/v1"
        combine(page, packets)
        case = snapshot(page)
        assert case["format"] == "soc-workflow/v2"
        assert case["workspace"]["detection"]["case_id"] == "LAB-008"
        # Standalone files are independently supplied. Derived metadata belongs to the dashboard stages.
        assert all(case["workspace"]["studies"][n]["origin"] == "file" for n in STUDIES)
        assert findings(page) == expected
        assert not errors, errors
    print(
        "PASS · 8 local apps, native inputs → matching results → 8 scoped files → matching dashboard. AI off. Workers stopped."
    )


if __name__ == "__main__":
    exercise()
