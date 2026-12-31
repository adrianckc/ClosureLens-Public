"""Build or verify the portable, network-independent interview file from the checked-in bundle."""

import argparse
from base64 import b64encode
from hashlib import sha256
from itertools import product
import json

from reporting import render
from workflow.brief import workflow_brief
from workflow.interview import InterviewOptions, PORTABLE, ROOT, stages, story

STATIC = ROOT / "static"


def payload():
    reports = {}
    for (key, view), language, zone in product(stages().items(), ("en", "zh-HK"), ("UTC", "HKT")):
        opt = InterviewOptions(language=language, zone=zone)
        reports[f"{key}-{language}-{zone}"] = render(
            workflow_brief(view, opt), opt, synthetic=True, interview=True
        )
    return dict(story=story(), ai=False, reports=reports)


def inline_json(data):
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False, sort_keys=True)
    return text.replace("&", r"\u0026").replace("<", r"\u003c").replace(">", r"\u003e")


def digest(text):
    return b64encode(sha256(text.encode("utf8")).digest()).decode("ascii")


def build():
    def read(filename):
        return (STATIC / filename).read_text(encoding="utf8")

    shell, css, js = (read("interview." + ext) for ext in ("html", "css", "js"))
    if "</style" in css.lower() or "</script" in js.lower():
        raise ValueError("Cannot safely inline the bundle")
    notices = "\n".join(
        (ROOT / name).read_text(encoding="utf8")
        for name in ("NOTICE", "LICENSE", "THIRD_PARTY_NOTICES.md")
    )
    if "--" in notices:
        raise ValueError("Check the third-party notices before embedding as a comment")
    icon = b64encode(read("workflow.svg").encode("utf8")).decode("ascii")
    policy = (
        f"default-src 'none'; script-src 'sha256-{digest(js)}'; style-src 'sha256-{digest(css)}'; "
        "img-src data:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
    )
    replace = {
        "</body>": f"<!--\n{notices}\n-->\n</body>",
        '<meta charset="utf-8">': f'<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="{policy}">',
        "/static/workflow.svg": "data:image/svg+xml;base64," + icon,
        '<link rel="stylesheet" href="/static/interview.css">': f"<style>{css}</style>",
        '<script src="/static/interview.js"></script>': (
            f'<script type="application/json" id="exercise">{inline_json(payload())}</script>\n'
            f"<script>{js}</script>"
        ),
    }
    for old, new in replace.items():
        if shell.count(old) != 1:
            raise ValueError(f"Unexpected interview shell at {old}")
        shell = shell.replace(old, new)
    return shell.encode("utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("build", "check"))
    result = parser.parse_args()
    output = build()
    if result.operation == "build":
        PORTABLE.write_bytes(output)
    elif not PORTABLE.is_file() or PORTABLE.read_bytes() != output:
        raise SystemExit("The portable demo is stale. Run npm run build then python interview.py build.")
    print(f"{PORTABLE.name} | {len(output):,} bytes | SHA-256 {sha256(output).hexdigest()}")
