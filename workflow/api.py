"""Same-origin routes for an in-memory, file-backed investigation workspace."""

import csv
from functools import lru_cache
import os
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import Field, ValidationError
from engine import POLICIES, VOCABULARY
from formats import PROFILES, Strict
from reporting import Options
from stage_exchange import checksum
from .actions import Begin, Change, begin, change
from .brief import GATES, STATUS, workflow_brief
from .core import Intake, analyze, compact, present, start, unpack
from .interview import InterviewReport, PORTABLE, stages, story
from .queue import Files, QueueReport, REASONS, queue_brief, triage
from .studies import ENGINES, export_stage

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = {
    "01-late": ["Late sign-in evidence", "遲到的登入證據"],
    "02-mixed": ["Three SIEMs, one identity", "三個 SIEM，同一個身分"],
    "03-clear": ["Ready for review", "等候獨立覆核"],
    "04-carry": ["Lost handover context", "交更遺漏跟進事項"],
    "05-soc": ["Finance mailbox · eight tools", "財務郵箱 · 八個工具"],
}


class Open(Strict):
    document: str


class Current(Open):
    revision: str = Field(pattern="^[a-f0-9]{64}$")


class Proposal(Current):
    change: Change


class Brief(Current):
    options: Options


def checked(fn, *args):
    try:
        return fn(*args)
    except ValidationError as exc:
        issue = exc.errors(include_input=False)[0]
        message = ".".join(str(x) for x in issue["loc"]) + " " + issue["msg"]
    except (
        KeyError,
        TypeError,
        AttributeError,
        IndexError,
        OverflowError,
        OSError,
        csv.Error,
        RecursionError,
        UnicodeError,
    ):
        message = "Check stage structure, identifiers and clocks"
    except ValueError as exc:
        message = str(exc)
    raise HTTPException(422, message[:180] or "Invalid workflow input")


def example(key):
    if key not in SAMPLES:
        raise HTTPException(404, "Unknown example")
    snap = unpack((ROOT / "workflow_samples" / (key + ".json")).read_text(encoding="utf8"))
    if snap.history:
        raise ValueError("Use a base snapshot for the sample catalog")
    return snap.workspace


@lru_cache(maxsize=1)
def sample_hashes():
    return {checksum(example(k).model_dump()) for k in SAMPLES}


def available():
    return (
        all((ROOT / "static" / ("workflow." + ext)).stat().st_size > 0 for ext in ("html", "js", "css"))
        and (analyze(example("01-late")).view["metrics"]["links"] == 1)
        and (set(analyze(example("05-soc")).view["studies"]) == set(ENGINES))
    )


def current(data, include_trace=False):
    snapshot = unpack(data.document)
    if snapshot.sha256 != data.revision:
        raise HTTPException(409, "The case changed. Reopen its latest snapshot.")
    return snapshot, analyze(snapshot.workspace, include_trace=include_trace)


def reopen(data):
    s = unpack(data.document)
    # Re-serialize without mutating the logged steps. Keep native integers on the Python side.
    document = compact(s.model_dump())
    if len(compact(document).encode("utf8")) > 3_750_000:
        raise ValueError("Use a smaller case snapshot")
    return dict(
        document=document,
        revision=s.sha256,
        view=analyze(s.workspace).view,
        history=[(i.action, i.recorded) for i in s.history],
    )


def propose(data):
    snapshot, analysis = current(data)
    candidate = change(analysis, data.change)
    response = present(candidate, snapshot, data.change.kind)
    response["base"] = snapshot.sha256
    return response


def install_workflow(app, deliver_report):
    router = APIRouter(prefix="/workflow")

    @router.get("")
    def desk():
        return FileResponse(ROOT / "static/workflow.html")

    @router.get("/interview")
    def interview():
        return FileResponse(ROOT / "static/interview.html")

    @router.get("/interview/story")
    def rehearsal():
        return dict(story=checked(story), ai=bool(os.getenv("SOC_LOCAL_MODEL")))

    @router.get("/interview/download")
    def portable():
        return FileResponse(PORTABLE, filename=PORTABLE.name)

    @router.post("/interview/reports/{kind}")
    def interview_report(kind: Literal["html", "pdf"], data: InterviewReport):
        view = checked(stages)[data.stage]
        doc = checked(workflow_brief, view, data.options)
        return deliver_report(kind, doc, data.options, {"metrics": view["metrics"]}, True, "-interview")

    @router.get("/config")
    def config():
        return dict(
            samples=SAMPLES,
            studies={n: m.IMPORTS for n, m in ENGINES.items()},
            profiles=PROFILES,
            policies=POLICIES,
            vocabulary={k: sorted(v) for k, v in VOCABULARY.items()},
            states=STATUS,
            gates=GATES,
            reasons=REASONS,
            ai=bool(os.getenv("SOC_LOCAL_MODEL")),
        )

    @router.get("/examples/{key}")
    def load(key: str):
        return checked(present, checked(example, key))

    @router.post("/open")
    def open_snapshot(data: Open):
        return checked(reopen, data)

    @router.post("/queue")
    def queue(data: Files):
        return checked(triage, data)

    @router.post("/queue/reports/{kind}")
    def queue_report(kind: Literal["html", "pdf"], data: QueueReport):
        result = checked(triage, data)
        doc = checked(queue_brief, result, data.options)
        synthetic = all(
            checksum(unpack(raw).workspace.model_dump()) in sample_hashes() for raw in data.documents
        )
        return deliver_report(kind, doc, data.options, result, synthetic, "-queue")

    @router.post("/begin")
    def begin_case(data: Begin):
        return checked(present, checked(begin, data))

    @router.post("/start")
    def join_cases(data: Intake):
        return checked(present, checked(start, data))

    @router.post("/preview")
    def preview(data: Proposal):
        return checked(propose, data)

    @router.post("/export/{kind}")
    def export_native(
        kind: Literal["detection", "review", "shift", "draft", "replay", "findings"], data: Current
    ):
        _, analysis = checked(current, data, kind == "findings")
        value, filename = {
            "detection": (analysis.workspace.detection, "MissedSignal-case"),
            "review": (analysis.linked, "ClosureLens-case"),
            "shift": (analysis.workspace.shift, "ShiftTrace-case"),
            "draft": (analysis.shift["draft"], "ShiftTrace-draft"),
            "replay": (analysis.detection, "MissedSignal-findings"),
            "findings": (analysis.review, "ClosureLens-findings"),
        }[kind]
        raw = checked(compact, value).encode("utf8")
        if len(raw) > 3_800_000:
            raise HTTPException(413, "Output too large for a standalone handoff. Export a narrower case.")
        return Response(
            raw,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{filename}.json"'},
        )

    @router.post("/analyses/{tool}/{kind}")
    def export_analysis(tool: str, kind: Literal["case", "stage", "findings"], data: Current):
        snapshot, _ = checked(current, data)
        if tool not in snapshot.workspace.studies:
            raise HTTPException(404, "Link the analysis before exporting")
        link = snapshot.workspace.studies[tool]
        value = export_stage(link) if kind == "stage" else link.packet["case"]
        if kind == "findings":
            value = dict(checked(ENGINES[tool].analyze, value), input_sha256=checksum(value))
        raw = checked(compact, value).encode("utf8")
        if len(raw) > 3_800_000:
            raise HTTPException(413, "Narrow the analysis before exporting")
        return Response(
            raw,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{tool}-{kind}.json"'},
        )

    @router.post("/reports/{kind}")
    def export_brief(kind: Literal["html", "pdf"], data: Brief):
        snapshot, analysis = checked(current, data)
        doc = checked(workflow_brief, analysis.view, data.options)
        synthetic = checksum(snapshot.workspace.model_dump()) in sample_hashes()
        return deliver_report(
            kind, doc, data.options, {"metrics": analysis.view["metrics"]}, synthetic, "-workflow"
        )

    app.include_router(router)
