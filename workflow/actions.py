"""Validated transitions. The browser decides whether to retain or discard a preview."""

from typing import Annotated, Literal

from pydantic import Field, StrictBool, StrictInt

from engine import apply_import, POLICIES
from extensions import Move, decide
from formats import Strict, Upload
from stage_exchange import checksum, identifier, read_stage
from .core import Analysis, Workspace, bundle, stamp
from .studies import FOLLOW_UP, follow_up
from .study_actions import Attach, ImportRows, Capacity, Practice, Respond, Plan, Tool, apply_study
from .upstream.shifttrace.extensions import Transfer, transfer
from .upstream.shifttrace.engine import analyze as replay_shifts


class Begin(Strict):
    detection: str
    tenant: str
    subject: str
    confirmed: StrictBool
    policy: str
    investigator: str
    owner: str
    severity: Literal["low", "medium", "high", "critical"]
    start: str
    end: str
    reviewed: str
    as_of: str
    counts: dict[str, StrictInt]


def begin(data):
    if not data.confirmed:
        raise ValueError("Confirm the tenant and subject first")
    detection = read_stage(data.detection, "MissedSignal", data.tenant, data.subject)
    key = detection["case_id"]
    checks = POLICIES.get(data.policy)
    if not checks or set(data.counts) != set(checks):
        raise ValueError("Provide the analyst's stated count for each required source")
    for value in (data.start, data.end, data.reviewed, data.as_of):
        stamp(value)
    claims = [
        dict(id=f"C{i}", source=source, action=action, count=data.counts[source], refs=[])
        for i, (source, action) in enumerate(checks.items())
    ]
    review = dict(
        case_id=key,
        subject=data.subject,
        policy=data.policy,
        investigator=identifier(data.investigator),
        start=data.start,
        end=data.end,
        reviewed=data.reviewed,
        as_of=data.as_of,
        evidence=[],
        claims=claims,
    )
    shift = dict(
        case_id=key,
        profile=detection.get("profile", "generic"),
        tenant=data.tenant,
        as_of=data.as_of,
        commitments=[],
        evidence=[],
        shifts=[
            dict(
                id="S1",
                time=data.as_of,
                owner=identifier(data.owner),
                severity=data.severity,
                state="investigating",
                note="Investigation opened",
                mentions=[],
                refs=[],
            )
        ],
    )
    return bundle(data.tenant, data.subject, detection, review, shift)


class RuleTarget(Strict):
    rule: int = Field(ge=0, le=11, strict=True)


class Trial(RuleTarget):
    kind: Literal["trial"]
    minutes: int = Field(ge=1, le=10080, strict=True)


class Events(RuleTarget):
    kind: Literal["events"]
    confirmed: StrictBool
    profile: str
    source: str
    data: str
    mapping: dict[str, str]
    path: str | None = None
    table: str | None = None
    complete: StrictBool


class Evidence(Strict):
    kind: Literal["evidence"]
    confirmed: StrictBool
    upload: Upload
    cutoff: str


class Claim(Strict):
    kind: Literal["claim"]
    id: str
    count: int = Field(ge=0, strict=True)
    refs: list[str]
    source: str | None = None
    action: str | None = None


class Reviewer(Strict):
    kind: Literal["reviewer"]
    investigator: str


class Decision(Strict):
    kind: Literal["decision"]
    action: Literal["approve", "escalate", "return"]
    reviewer: str
    reason: str


class Handover(Strict):
    kind: Literal["handover"]
    confirmed: StrictBool
    shift_id: str
    at: str
    owner: str
    due: str | None = None
    note: str
    extra_task: str | None = None
    studies: list[Tool] = Field(default_factory=list, max_length=4)


class Acknowledge(Strict):
    kind: Literal["acknowledge"]
    owner: str


class Resolve(Strict):
    kind: Literal["resolve"]
    shift_id: str
    at: str
    owner: str
    items: list[str] = Field(min_length=1, max_length=120)
    reason: str
    proof_id: str
    source: str
    event: str
    received: str


class Clock(Strict):
    kind: Literal["clock"]
    at: str
    include_review: StrictBool = False


class Close(Strict):
    kind: Literal["close"]
    confirmed: StrictBool
    shift_id: str
    at: str
    owner: str
    reason: str


Change = Annotated[
    Trial
    | Events
    | Evidence
    | Claim
    | Reviewer
    | Decision
    | Handover
    | Acknowledge
    | Resolve
    | Clock
    | Close
    | Attach
    | ImportRows
    | Capacity
    | Practice
    | Respond
    | Plan,
    Field(discriminator="kind"),
]


def new_row(current, a, owner, note):
    v = current.view
    when = stamp(a.at)
    if when < stamp(v["shift_as_of"]) or when <= stamp(v["shifts"][-1]["time"]):
        raise ValueError("The new shift must follow the latest shift and cover the current cutoff")
    if v["decisions"] and when < stamp(v["decisions"][-1]["at"]):
        raise ValueError("Use a shift at or after the latest recorded decision")
    work = v["tasks"]
    return dict(
        id=identifier(a.shift_id),
        time=a.at,
        owner=identifier(owner),
        severity=v["severity"],
        state="investigating",
        note=note,
        mentions=[x["id"] for x in work],
        refs=sorted({ref for x in work for ref in x["refs"]}),
    )


def assign(current, case, a):
    if not a.confirmed:
        raise ValueError("Verify scope before transferring work")
    v = current.view
    row = new_row(current, a, a.owner, a.note)
    if not (v["pending"] or v["tasks"] or a.extra_task or a.studies):
        raise ValueError("Nothing to transfer. Specify a manual follow-up if needed.")
    if (v["pending"] or a.extra_task or a.studies) and (not a.due or stamp(a.due) <= stamp(a.at)):
        raise ValueError("Set a deadline later than the handover")
    case["as_of"] = a.at
    case["shifts"].append(row)
    if v["pending"]:
        # Use the native proposal and keep open tasks with their original IDs and deadlines.
        findings = current.review
        digest = checksum(findings)
        previous = {
            t["id"]
            for t in case["commitments"]
            if t.get("origin_digest") == digest
            and t.get("kind") == "review"
            and t["detail"] in {"ClosureLens / " + k for k in v["pending"]}
        }
        if previous:
            settled = {key for shift in v["shifts"] for key in shift["resolved"]}
            if not previous <= settled:
                raise ValueError("Check earlier work before reopening this failure")
            # A verified resolution followed by recurrence is a new transfer, with explicit lineage.
            findings = dict(findings, workflow_recurrence=dict(shift=row["id"], resolved=sorted(previous)))
        proposal = transfer(
            Transfer(case=case, findings=findings, shift=row["id"], due=a.due, tenant_verified=a.confirmed)
        )
        for item in proposal["case"]["commitments"][len(case["commitments"]) :]:
            if item["detail"] in {"ClosureLens / " + code for code in v["pending"]}:
                case["commitments"].append(item)
                row["mentions"].append(item["id"])
    if len(set(a.studies)) != len(a.studies):
        raise ValueError("Select each follow-up once")
    for name in a.studies:
        study = v["studies"].get(name)
        if name not in FOLLOW_UP or not study or study["work"] != "available" or study["stale"]:
            raise ValueError("Choose a current, unassigned analysis. Training cannot create work.")
        item = follow_up(name, study["digest"], row["id"], a.due)
        case["commitments"].append(item)
        row["mentions"].append(item["id"])
    if a.extra_task:
        key = "Follow-up-" + row["id"]
        case["commitments"].append(
            dict(id=key, opened=row["id"], kind="action", detail=a.extra_task, due=a.due)
        )
        row["mentions"].append(key)
    if set(replay_shifts(case)["open"]) != set(row["mentions"]):
        raise ValueError("Check transferred work against the receiving shift")


def same_owner(v, name):
    if not v["owner"] or identifier(name).casefold() != v["owner"].casefold():
        raise ValueError("The named owner must confirm this handover")


def resolve(current, case, a):
    v = current.view
    same_owner(v, a.owner)
    if not v["acknowledged"]:
        raise ValueError("Acknowledge the current shift before recording a resolution")
    active = {x["id"]: x for x in v["tasks"]}
    if len(set(a.items)) != len(a.items) or not set(a.items) <= active.keys():
        raise ValueError("Resolve distinct open work only")
    for k in a.items:
        item = active[k]
        if k in v["study_tasks"]:
            at = {key: s["time"] for s in v["shifts"] for key in s["opened"]}[k]
            if stamp(a.received) < stamp(at):
                raise ValueError("Use proof received since the analysis was handed over")
        if item["kind"] == "review" and item["detail"] in {"ClosureLens / " + f for f in v["failed"]}:
            raise ValueError("Reconcile the failed check before resolving its work")
    proof = identifier(a.proof_id)
    if not stamp(a.event) <= stamp(a.received) <= stamp(a.at):
        raise ValueError("Proof must have been received by the resolution")
    row = new_row(current, a, a.owner, a.reason)
    row.update(
        acknowledged_by=a.owner, resolutions=[dict(item=k, reason=a.reason, refs=[proof]) for k in a.items]
    )
    row["refs"] = sorted(set(row["refs"]) | {proof})
    case["evidence"].append(
        dict(id=proof, source=identifier(a.source), time=a.event, received=a.received, items=a.items)
    )
    case["shifts"].append(row)
    case["as_of"] = a.at
    if set(replay_shifts(case)["open"]) != set(active) - set(a.items):
        raise ValueError("The stated proof does not support all requested resolutions")


def close(current, case, a):
    v = current.view
    same_owner(v, a.owner)
    if not a.confirmed or v["status"] != "approved" or v["hold"] or v["failed"] or not v["acknowledged"]:
        raise ValueError("Confirm closure with a current approval, accepted shift and no outstanding work")
    row = new_row(current, a, a.owner, a.reason)
    proof = "CL-approval-" + v["decision"]["head"]
    # This receipt attests to a local review decision only. It never stands in for SIEM evidence.
    approved = v["decisions"][-1]["at"]
    case["evidence"].append(dict(id=proof, source="ClosureLens", time=approved, received=a.at, items=[]))
    row.update(
        acknowledged_by=a.owner, state="closed", reason=a.reason, decision_refs=[proof], refs=[proof]
    )
    case["shifts"].append(row)
    case["as_of"] = a.at
    result = replay_shifts(case)
    if result["hold"] or not result["timeline"][-1]["decision_supported"]:
        raise ValueError("Check the supporting approval and shift context")


def update_claim(current, review, a):
    v = current.view
    entry = next((item for item in review["claims"] if item["id"] == a.id), None)
    if entry is None:
        if [a.source, a.action] not in v["missing_checks"]:
            raise ValueError("Only missing required checks may be added")
        entry = dict(id=identifier(a.id), source=a.source, action=a.action)
        review["claims"].append(entry)
    elif a.source is not None or a.action is not None:
        raise ValueError("An existing claim must retain its source and action")
    refs = {e["id"] for e in v["evidence"] if e["included"] and e["source"] == entry["source"]}
    if set(a.refs) - refs:
        raise ValueError("Choose available evidence for the same source")
    entry.update(count=a.count, refs=a.refs)


def change(current: Analysis, a: Change) -> Workspace:
    w = current.workspace.model_copy(deep=True)
    v = current.view
    if isinstance(a, (Attach, ImportRows, Capacity, Practice, Respond, Plan)):
        apply_study(current, w, a)
    elif isinstance(a, (Trial, Events)):
        if a.rule >= len(v["rules"]):
            raise ValueError("Choose a rule in this case")
        rule = [w.detection, *w.detection.get("related_rules", [])][a.rule]
        if isinstance(a, Trial):
            rule["trial"] = a.minutes
        else:
            if not a.confirmed or any(not k.strip() or not val.strip() for k, val in a.mapping.items()):
                raise ValueError("Verify the scope and use nonempty field mappings")
            rule.update(
                profile=a.profile,
                source=identifier(a.source),
                rows=a.data,
                mapping=a.mapping,
                table_name=a.table or None,
                records_path=a.path or None,
                complete=a.complete,
                estimate=False,
            )
    elif isinstance(a, Evidence):
        if not a.confirmed:
            raise ValueError("Confirm the evidence belongs to this scope")
        w.review, _ = apply_import(w.review, a.upload)
        rec = w.review["evidence"][-1]
        if rec["source"] not in {s["source"] for s in v["coverage"]}:
            raise ValueError("Select an in-scope source")
        if stamp(rec["end"]) <= stamp(v["start"]) or stamp(rec["start"]) >= stamp(v["end"]):
            raise ValueError("The export does not overlap the investigation")
        if stamp(a.cutoff) < max(stamp(rec["received"]), stamp(v["as_of"])):
            raise ValueError("Use a cutoff covering both the current evidence and new receipt")
        w.review["as_of"] = a.cutoff
        if stamp(a.cutoff) > stamp(v["shift_as_of"]):
            w.shift["as_of"] = a.cutoff
    elif isinstance(a, Claim):
        update_claim(current, w.review, a)
    elif isinstance(a, Reviewer):
        w.review["investigator"] = identifier(a.investigator)
    elif isinstance(a, Decision):
        if a.action == "approve" and not v["can_approve"]:
            raise ValueError(
                "Check the investigator, receipts beyond the cutoff, review gates and shift holds first"
            )
        move = Move(
            action=a.action,
            reviewer=identifier(a.reviewer),
            reason=a.reason,
            head=v["decision"]["head"],
            fingerprint=v["decision"]["fingerprint"],
        )
        proposal = decide(current.linked, move)
        w.review["decisions"] = proposal["case"]["decisions"]
        if stamp(w.review["decisions"][-1]["at"]) < stamp(v["shift_as_of"]):
            raise ValueError("A review decision must cover the current shift cutoff")
    elif isinstance(a, Handover):
        assign(current, w.shift, a)
    elif isinstance(a, Acknowledge):
        same_owner(v, a.owner)
        if v["acknowledged"]:
            raise ValueError("This shift is already acknowledged")
        if w.shift["shifts"][-1].get("acknowledged_by"):
            raise ValueError("Reconcile the conflicting acknowledgment before continuing")
        w.shift["shifts"][-1]["acknowledged_by"] = a.owner
    elif isinstance(a, Resolve):
        resolve(current, w.shift, a)
    elif isinstance(a, Close):
        close(current, w.shift, a)
    elif isinstance(a, Clock):
        if stamp(a.at) <= stamp(v["as_of" if a.include_review else "shift_as_of"]):
            raise ValueError("Choose a later cutoff")
        if a.include_review:
            w.review["as_of"] = a.at
        if stamp(a.at) > stamp(v["shift_as_of"]):
            w.shift["as_of"] = a.at
    return w
