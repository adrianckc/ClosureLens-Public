"""Run three primary stages and up to five linked analyses over one local investigation."""

from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import pairwise
import json
from typing import Literal

from pydantic import Field, StrictBool

from closurelens_review.quality import reviewer_key
from engine import Case as ReviewCase, analyze as review_case
from formats import PROFILES, Strict
from stage_exchange import checksum, check_scope, decode_file, read_stage
from .upstream.missedsignal import engine as replay
from .upstream.shifttrace import engine as shifts
from .studies import Link, connect, study_views, open_study_tasks
from .graph import investigation_graph

FORMAT = "soc-workflow/v1"
EXTENDED = "soc-workflow/v2"
ActionName = Literal[
    "events",
    "trial",
    "evidence",
    "claim",
    "reviewer",
    "decision",
    "handover",
    "acknowledge",
    "resolve",
    "clock",
    "close",
    "attach",
    "import_rows",
    "capacity",
    "practice",
    "respond",
    "plan",
]


class Workspace(Strict):
    tenant: str
    detection: dict
    review: dict
    shift: dict
    studies: dict[str, Link] = Field(default_factory=dict, max_length=5, exclude_if=lambda x: not x)


class Step(Strict):
    action: ActionName
    recorded: str
    before: str = Field(pattern="^[a-f0-9]{64}$")
    after: str = Field(pattern="^[a-f0-9]{64}$")


class Snapshot(Strict):
    format: Literal["soc-workflow/v1", "soc-workflow/v2"]
    workspace: Workspace
    history: list[Step] = Field(max_length=500)
    sha256: str = Field(pattern="^[a-f0-9]{64}$")


class Intake(Strict):
    tenant: str
    subject: str
    confirmed: StrictBool
    detection: str
    review: str
    shift: str
    studies: list[str] = Field(default_factory=list, max_length=5)


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def stamp(value):
    if not isinstance(value, str):
        raise ValueError("Use ISO dates with an explicit UTC offset")
    d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError("Use ISO dates with an explicit UTC offset")
    return d.astimezone(timezone.utc)


def unpack(document):
    snapshot = Snapshot.model_validate(decode_file(document))
    if snapshot.format != (EXTENDED if snapshot.workspace.studies else FORMAT):
        raise ValueError("Check the workflow version and linked analyses")
    if checksum(snapshot.model_dump(exclude={"sha256"})) != snapshot.sha256:
        raise ValueError("Workflow checksum mismatch. Reopen the original snapshot.")
    history = snapshot.history
    if any(a.after != b.before for a, b in pairwise(history)):
        raise ValueError("Workflow history is discontinuous")
    if history and history[-1].after != checksum(snapshot.workspace.model_dump()):
        raise ValueError("The current input differs from the last recorded step")
    for step in history:
        stamp(step.recorded)
    return snapshot


def pack(case, prior=None, action=None):
    body = dict(format=EXTENDED if case.studies else FORMAT, workspace=case.model_dump(), history=[])
    if prior is not None:
        before, after = checksum(prior.workspace.model_dump()), checksum(body["workspace"])
        if before == after:
            raise ValueError("No change to apply")
        if len(prior.history) >= 500:
            raise ValueError("History limit reached. Export the stages before starting another file.")
        body["history"] = [step.model_dump() for step in prior.history]
        body["history"].append(
            Step(
                action=action, recorded=datetime.now(timezone.utc).isoformat(), before=before, after=after
            ).model_dump()
        )
    total = checksum(body)
    document = compact(dict(body, sha256=total))
    # Reserve space for the escaped document, control fields and report options in future 4 MB requests.
    if len(compact(document).encode("utf8")) > 3_750_000:
        raise ValueError("Combined case too large. Narrow the exported scope.")
    return document, total, body["history"]


def make_stage(case):
    related = case.get("related_rules", [])
    if not isinstance(related, list) or len(related) > 11:
        raise ValueError("Use up to eleven related rules")
    for raw in [case, *related]:
        if not isinstance(raw, dict) or raw.get("profile", "generic") not in PROFILES:
            raise ValueError("Select a known profile or use Custom with an explicit clock")
    result = replay.analyze(case)
    result["input_sha256"] = checksum(case)
    return result


def bundle(tenant, subject, detection, review, shift):
    keys = {
        check_scope(name, case, tenant, subject)
        for name, case in (("MissedSignal", detection), ("ClosureLens", review), ("ShiftTrace", shift))
    }
    if len(keys) != 1:
        raise ValueError("All three case IDs must match exactly")
    review = dict(review)
    attached = review.pop("detection", None)
    if attached is not None and checksum(attached) != checksum(make_stage(detection)):
        raise ValueError("The attached replay differs from the supplied detection. Reconcile it first.")
    return Workspace(tenant=tenant, detection=detection, review=review, shift=shift)


def start(data):
    if not data.confirmed:
        raise ValueError("Confirm the tenant and subject across all inputs")
    cases = [
        read_stage(raw, name, data.tenant, data.subject)
        for name, raw in (
            ("MissedSignal", data.detection),
            ("ClosureLens", data.review),
            ("ShiftTrace", data.shift),
        )
    ]
    attached = cases[1].pop("mail_context", None)
    w = bundle(data.tenant, data.subject, *cases)
    if data.studies:
        connect(w, data.studies)
    if attached is not None and checksum(attached) != checksum(analyze(w).linked.get("mail_context")):
        raise ValueError("Supply the matching ExposureLedger stage and current handover for this review")
    return w


@dataclass
class Analysis:
    workspace: Workspace
    detection: dict
    linked: dict
    review: dict
    shift: dict
    view: dict


def rule_view(rule, diagnostic):
    audit = rule["import_audit"]
    runs = []
    for i, r in enumerate(rule["runs"]):
        runs.append(
            dict(
                execution=r["execution"],
                late_ids=r["late"],
                matched_ids=r["matched"],
                at=r["at"],
                start=r["start"],
                end=r["end"],
                result=r["result"],
                prediction=r["prediction"],
                alerts=r["observed_alerts"],
                late=len(r["late"]),
                matched=len(r["matched"]),
                unknown=len(r["unknown"]) + len(r["missing"]),
                ticket=r["ticket"],
                trial=rule["trial"][i]["prediction"] if rule["trial"] else None,
            )
        )
    return dict(
        name=diagnostic["id"],
        profile=rule["profile"],
        source=rule["source"],
        lookback=rule["lookback"],
        comparison=rule["comparison"],
        threshold=rule["threshold"],
        coverage=audit["complete"],
        warnings=len(audit["warnings"]),
        generated=audit["generated_ids"],
        mapping=audit["mapping"],
        timeline=rule["timeline"],
        format=audit["format"],
        events=audit["rows"],
        warning_text=audit["warnings"],
        runs=runs,
        estimated=rule["mode"] == "Estimated visibility",
        findings=[dict(code=f["code"], level=f["level"], run=f["run"]) for f in diagnostic["findings"]],
        validation=diagnostic["validation"]["verdict"],
    )


def gate_work(shift, failed):
    # Only live, previously imported review commitments satisfy a transfer plan.
    open_items = set(shift["open"])
    covered = {}
    for item in shift["commitments"]:
        if item["id"] not in open_items or item.get("kind") != "review" or not item.get("origin_digest"):
            continue
        for code in failed:
            if (
                item["detail"] == "ClosureLens / " + code
                and item["id"] == "CL-" + code + "-" + item["origin_digest"][:8]
            ):
                if code in covered:
                    raise ValueError("Reconcile duplicate open review commitments")
                covered[code] = item["id"]
    return covered


def status(failed, state, shift, pending, acknowledged):
    if state == "stale":
        return "recheck"
    if state == "escalate":
        return "escalated"
    if not acknowledged:
        return "accept"
    if state == "return":
        return "returned"
    if failed:
        return "evidence" if pending else "assigned"
    if shift["hold"]:
        return "handover"
    return "approved" if state == "approve" else "review"


def closure_state(case, head, approved, shift, status):
    """Only a shift with proof of the current approval can complete the workflow."""
    if status != "approved":
        return status
    last = case.shifts[-1]
    proof = "CL-approval-" + head
    if (
        last.state == "closed"
        and shift["timeline"][-1]["decision_supported"]
        and proof in last.decision_refs
        and last.time >= approved
        and any(
            e.id == proof and e.time == approved and e.source == "ClosureLens" and e.received <= last.time
            for e in case.evidence
        )
    ):
        return "closed"
    return "recheck" if approved < last.time else status


def analyze(w, *, include_trace=False):
    subject = w.review.get("subject")
    case_ids = [
        check_scope(name, case, w.tenant, subject)
        for name, case in (
            ("MissedSignal", w.detection),
            ("ClosureLens", w.review),
            ("ShiftTrace", w.shift),
        )
    ]
    if len(set(case_ids)) != 1 or "detection" in w.review or "mail_context" in w.review:
        raise ValueError("Use one case ID and separate replay inputs")
    detection = make_stage(w.detection)
    # Bound repeated references before embedding a replay in the evidence fingerprint.
    if len(compact(detection).encode("utf8")) > 6_000_000:
        raise ValueError("Replay output too large for a combined review. Narrow the export or run history.")
    linked = dict(w.review, detection=detection)
    case = ReviewCase.model_validate(linked)
    shift_case = shifts.Case.model_validate(w.shift)
    outputs = [detection, *detection["related_replays"]]
    if any(stamp(row["at"]) > case.as_of for rule in outputs for row in rule["runs"]):
        raise ValueError("The review cutoff must include every detection execution")
    if shift_case.as_of < case.as_of:
        raise ValueError("The shift cutoff must not precede the review cutoff")
    shift = shifts.analyze(w.shift)
    rules = [
        rule_view(rule, diag) for rule, diag in zip(outputs, detection["diagnostics"]["rules"], strict=True)
    ]
    # Use the same normalized identifiers and times that ShiftTrace validated.
    records = shift_case.model_dump(mode="json")
    studies, mailbox = study_views(w, case, shift, rules, records)
    linked_tasks = open_study_tasks(records, shift)
    mail_hold = bool(mailbox and mailbox.hold)
    if mailbox:
        linked["mail_context"] = mailbox.model_dump(mode="json")
    review = review_case(linked, include_trace=include_trace)
    review["input_sha256"] = checksum(linked)
    failed = sorted(gate for gate, ok in review["gates"].items() if not ok)
    covered = gate_work(dict(shift, commitments=w.shift["commitments"]), failed)
    pending = [k for k in failed if k not in covered]
    last = shift_case.shifts[-1]
    acknowledged = bool(
        last.owner and last.acknowledged_by and last.owner.casefold() == last.acknowledged_by.casefold()
    )
    evidence = [
        dict(
            id=e.id,
            source=e.source,
            start=e.start.isoformat(),
            end=e.end.isoformat(),
            received=e.received.isoformat(),
            status=e.status,
            profile=e.profile,
            events=len(e.events),
            rows=[event.model_dump(mode="json") for event in e.events] if e.received <= case.as_of else [],
            included=e.received <= case.as_of and e.start < case.end and e.end > case.start,
        )
        for e in case.evidence
    ]
    executions = [run for rule in rules for run in rule["runs"]]
    deferred = [
        e.id for e in case.evidence if e.received > case.as_of and e.start < case.end and e.end > case.start
    ]
    state = review["review"]["state"]
    linked_ids = set()
    for row in review["handoff"]:
        for match in row["late_matches"]:
            linked_ids.add((row["rule"], match["event"]))
    metrics = dict(
        rules=len(rules),
        runs=len(executions),
        late_runs=sum(r["prediction"] == "LATE_ARRIVAL" for r in executions),
        alerts=sum(r["alerts"] or 0 for r in executions),
        unknown_alerts=sum(r["alerts"] is None for r in executions),
        incomplete=sum(not r["coverage"] for r in rules),
        deferred=len(deferred),
        links=len(linked_ids),
        ambiguous=sum(len(x["ambiguous_events"]) for x in review["handoff"]),
        quality=review["quality"],
        original_quality=review["previous"]["quality"],
        failed=len(failed),
        blockers=len(review["blockers"]),
        changes=len(review["changes"]),
        new_work=len(pending),
        open=len(shift["open"]),
        overdue=shift["metrics"]["Overdue"],
        omitted=shift["metrics"]["Missing now"],
        analyses=len(studies),
        mail_hold=int(mail_hold),
        study_work=len(linked_tasks),
    )
    progress = status(failed, state, shift, pending, acknowledged)
    if mail_hold and progress in ("review", "approved", "handover"):
        progress = "mail"
    if any(review["review"]["holds"].values()) and progress in ("review", "approved", "assigned"):
        progress = "evidence"
    if state == "approve":
        progress = closure_state(
            shift_case, review["review"]["head"], case.decisions[-1].at, shift, progress
        )
    view = dict(
        case_id=case_ids[0],
        tenant=w.tenant,
        subject=subject,
        policy=case.policy,
        investigator=case.investigator,
        blockers=review["blockers"],
        unresolved=case.unresolved,
        statements=review["statements"],
        shared=detection["diagnostics"]["shared"],
        received_later=review["received_later"],
        deferred=deferred,
        studies=studies,
        study_tasks=linked_tasks,
        mail_hold=mail_hold,
        can_approve=bool(
            reviewer_key(case.investigator) and not (
                review["blockers"] or failed or any(review["review"]["holds"].values()) or shift["hold"]
            )
        ),
        start=case.start.isoformat(),
        end=case.end.isoformat(),
        reviewed=case.reviewed.isoformat(),
        as_of=case.as_of.isoformat(),
        shift_as_of=shift["as_of"],
        rules=rules,
        evidence=evidence,
        failed=failed,
        covered=covered,
        pending=pending,
        metrics=metrics,
        decision=review["review"],
        decisions=[x.model_dump(mode="json") for x in case.decisions],
        status=progress,
        owner=last.owner,
        acknowledged=acknowledged,
        shift_id=last.id,
        severity=shift["draft"]["severity_to_review"],
        claims=[dict(r, refs=c.refs) for r, c in zip(review["claims"], case.claims, strict=True)],
        before=review["previous"]["claims"],
        gates=review["gates"],
        previous_gates=review["previous"]["gates"],
        coverage=review["sources"],
        missing_checks=review["missing_checks"],
        handoff=review["handoff"],
        shifts=[
            dict(
                row,
                note=s.note,
                acknowledged_by=s.acknowledged_by,
                reason=s.reason,
                decisions=s.decision_refs,
                resolutions=[r.model_dump() for r in s.resolutions],
            )
            for row, s in zip(shift["timeline"], shift_case.shifts, strict=True)
        ],
        tasks=shift["draft"]["work"],
        hold=shift["hold"],
        profiles=sorted(
            {x["profile"] for x in rules}
            | {e.profile for e in case.evidence}
            | {shift_case.profile}
            | {profile for s in studies.values() for profile in s["profiles"]}
        ),
    )
    view["graph"] = investigation_graph(view)
    return Analysis(w, detection, linked, review, shift, view)


def present(case, prior=None, action=None):
    doc, rev, history = pack(case, prior, action)
    return dict(
        document=doc,
        revision=rev,
        view=analyze(case).view,
        history=[(s["action"], s["recorded"]) for s in history],
    )
