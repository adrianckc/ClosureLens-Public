"""Explicit, reversible proposals for specialist inputs. All results come from the native engines."""

from datetime import timedelta
from typing import Annotated, Literal

from pydantic import Field, StrictBool, StrictInt

from engine import Case as ReviewCase
from formats import Strict, Upload, digest
from stage_exchange import packet
from .core import stamp
from .studies import (
    ENGINES,
    Link,
    connect,
    observe,
    receipt_basis,
    run_basis,
    scope,
    impact,
    queue,
    sight,
    training,
)
from .upstream.secondlook.extensions import Response, respond

Tool = Literal["ExposureLedger", "BlockImpact", "SightImpact", "QueueTwin", "SecondLook"]


class Confirmed(Strict):
    confirmed: StrictBool


class Attach(Confirmed):
    kind: Literal["attach"]
    documents: list[str] = Field(min_length=1, max_length=5)
    native: Tool | None = None
    investigation_id: str


class ImportRows(Confirmed):
    kind: Literal["import_rows"]
    tool: Tool
    upload: Upload


class Practice(Confirmed):
    kind: Literal["practice"]
    cue: Literal["prior", "authority", "automation", "severity", "fatigue", "hypothesis"]


class Respond(Confirmed):
    kind: Literal["respond"]
    answer: training.Decision


class Capacity(Confirmed):
    kind: Literal["capacity"]
    minutes: StrictInt = Field(ge=1, le=1440)
    l2_minutes: StrictInt = Field(ge=0, le=1440)
    sla: StrictInt = Field(ge=1, le=43200)
    horizon: StrictInt = Field(ge=1, le=43200)
    l1: StrictInt = Field(ge=0, le=100)
    l2: StrictInt = Field(ge=0, le=100)
    severity: Literal["critical", "high", "medium", "low"]


class Staffing(Strict):
    tool: Literal["QueueTwin"]
    shift: str
    l1: StrictInt = Field(ge=0, le=100)
    l2: StrictInt = Field(ge=0, le=100)


class Telemetry(Strict):
    tool: Literal["SightImpact"]
    source: str
    days: StrictInt = Field(ge=1, le=3650)
    sample: StrictInt = Field(ge=0, le=100)


class Network(Strict):
    tool: Literal["BlockImpact"]
    review_days: StrictInt = Field(ge=0, le=365)
    # A candidate from the ledger still needs its own analyst-supplied validity and confidence.
    destination: impact.Intel | None = None


class Plan(Confirmed):
    kind: Literal["plan"]
    update: Annotated[Staffing | Telemetry | Network, Field(discriminator="tool")]


def capacity_case(rules, a):
    runs = [(i, j, rule, r) for i, rule in enumerate(rules, 1) for j, r in enumerate(rule["runs"], 1)]
    if not runs or any(r["alerts"] is None for *_, r in runs):
        raise ValueError("Supply a recorded alert count for every run. Predictions cannot fill gaps.")
    if not 1 <= sum(r["alerts"] for *_, r in runs) <= 10000:
        raise ValueError("Use 1–10,000 recorded alerts or link a separate QueueTwin case")
    first = min(stamp(r["at"]) for *_, r in runs)
    end = max(stamp(r["at"]) for *_, r in runs) + timedelta(minutes=a.horizon)
    profiles = {r["profile"] for r in rules}
    return dict(
        case_id="QT-" + run_basis(rules)[:16],
        profile=next(iter(profiles)) if len(profiles) == 1 else "generic",
        shifts=[dict(id="Window", start=first.isoformat(), end=end.isoformat(), l1=a.l1, l2=a.l2)],
        alerts=[
            dict(
                id=f"R{i}-X{j}-{n + 1}",
                time=r["at"],
                rule=rule["name"],
                severity=a.severity,
                minutes=a.minutes,
                l2_minutes=a.l2_minutes,
            )
            for i, j, rule, r in runs
            for n in range(r["alerts"])
        ],
        sla_minutes={k: a.sla for k in queue.LEVELS},
        scenario=dict(staffing={}, changes=[]),
    )


def apply_study(current, w, a):
    if not a.confirmed:
        raise ValueError("Confirm scope and assumptions before changing a linked analysis")
    if isinstance(a, Attach):
        if a.investigation_id != w.detection["case_id"]:
            raise ValueError("Confirm the active investigation ID exactly")
        connect(w, a.documents, a.native)
        return

    def put(name, case, origin="file", basis=None, imports=None):
        w.studies[name] = Link(
            packet=packet(name, case, *scope(w)), origin=origin, basis=basis, imports=imports or {}
        )

    if isinstance(a, Capacity):
        rules = current.view["rules"]
        put(queue.NAME, capacity_case(rules, a), "runs", run_basis(rules))
        return
    if isinstance(a, Practice):
        c = ReviewCase.model_validate(current.linked)
        key = receipt_basis(c)
        profiles = {
            e.profile for e in c.evidence if e.received <= c.as_of and e.start < c.end and e.end > c.start
        }
        case = dict(
            case_id="SL-" + key[:16],
            profile=next(iter(profiles)) if len(profiles) == 1 else "generic",
            cue_type=a.cue,
            evidence=observe(c),
            trials=[],
        )
        put(training.NAME, case, "receipts", key)
        return
    name = training.NAME if isinstance(a, Respond) else a.update.tool if isinstance(a, Plan) else a.tool
    if name not in w.studies:
        raise ValueError("Link this analysis first")
    link = w.studies[name]
    case = link.packet["case"]
    if isinstance(a, ImportRows):
        if a.upload.profile == "custom" and not a.upload.mapping.get("time"):
            raise ValueError("Specify the Custom time column")
        updated, audit = ENGINES[name].apply_import(case, a.upload)
        put(name, updated, "rows", imports={**link.imports, a.upload.target: audit})
        return
    if current.view["studies"][name]["stale"]:
        raise ValueError("Rebuild from current inputs or link a separately verified case")
    if isinstance(a, Respond):
        case = respond(Response(case=case, snapshot=digest(case), response=a.answer))["case"]
    elif isinstance(a, Plan):
        u = a.update
        if isinstance(u, Staffing):
            if u.shift not in {s["id"] for s in case["shifts"]}:
                raise ValueError("Choose a shift in the linked scenario")
            case["scenario"]["staffing"][u.shift] = dict(l1=u.l1, l2=u.l2)
        elif isinstance(u, Telemetry):
            if u.source not in {s["id"] for s in case["sources"]}:
                raise ValueError("Choose a known telemetry source")
            case["scenario"][u.source] = sight.Level(days=u.days, sample=u.sample).model_dump()
        elif isinstance(u, Network):
            case["review_days"] = u.review_days
            if u.destination:
                d = u.destination
                mail = current.view["studies"].get("ExposureLedger", {})
                if (
                    d.kind != "domain"
                    or d.subdomains
                    or d.value not in {r["domain"] for r in mail.get("domains", [])}
                ):
                    raise ValueError("Use one exact domain from a confirmed external delivery")
                case["indicator"] = d.model_dump(mode="json")
    put(name, case, link.origin, link.basis, link.imports)
