"""Scope, recalculate and compare optional analyses. No source is loaded dynamically."""

from datetime import datetime
from typing import Literal

from pydantic import Field

from engine import MailContext
from formats import PROFILES, Strict
from stage_exchange import STUDIES, check_study, checksum, decode_file, packet
from .upstream.exposureledger import engine as exposure
from .upstream.blockimpact import engine as impact
from .upstream.sightimpact import engine as sight
from .upstream.queuetwin import engine as queue
from .upstream.secondlook import engine as training

ENGINES = {m.NAME: m for m in (exposure, impact, sight, queue, training)}
FOLLOW_UP = {
    "ExposureLedger": "Reconcile delivery traces and missing coverage",
    "BlockImpact": "Verify service owners, exceptions and historical impact",
    "SightImpact": "Check telemetry coverage and affected rules",
    "QueueTwin": "Validate capacity assumptions against the roster",
}


class ImportAudit(Strict):
    profile: str
    format: str = Field(min_length=1, max_length=120)
    rows: int = Field(ge=1, le=20000, strict=True)
    warnings: list[str] = Field(max_length=0)
    file_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    mapping: dict[str, str] = Field(min_length=1, max_length=32)


class Link(Strict):
    packet: dict
    origin: Literal["file", "rows", "receipts", "runs"] = "file"
    basis: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    # SIEM file provenance for individual replacement tables, never the original delimited rows.
    imports: dict[str, ImportAudit] = Field(default_factory=dict, max_length=4)


def export_stage(link):
    """Keep derived clocks and SIEM table origins when moving between workspaces."""
    if link.origin == "file":
        return link.packet
    value = {k: v for k, v in link.packet.items() if k != "sha256"}
    value["provenance"] = link.model_dump(exclude={"packet"})
    return dict(value, sha256=checksum(value))


def scope(w):
    return (w.tenant, w.review["subject"], w.detection["case_id"])


def connect(w, documents, native=None):
    """Batch is atomic. Normalize only explicitly authorized native imports."""
    incoming = {}
    for raw in documents:
        obj = decode_file(raw)
        if native:
            if len(documents) != 1 or native not in STUDIES or "format" in obj:
                raise ValueError("Choose one original native analysis case")
            obj = packet(native, obj, *scope(w))
        if "provenance" in obj:
            meta = obj["provenance"]
            if (
                not isinstance(meta, dict)
                or set(meta) != {"origin", "basis", "imports"}
                or obj.get("tool") not in STUDIES
                or not isinstance(obj.get("case"), dict)
            ):
                raise ValueError("Check the analysis provenance")
            original = packet(obj["tool"], obj["case"], *scope(w))
            link = Link(packet=original, **meta)
            if obj != export_stage(link):
                raise ValueError("Check the analysis digest, scope and source metadata")
        else:
            link = Link(packet=obj)
        name = check_study(link.packet, *scope(w))
        if name in incoming:
            raise ValueError("Select one version per analysis")
        incoming[name] = link
    w.studies.update(incoming)


def work_id(tool, digest):
    return f"SOC-{tool}-{digest[:16]}"


def follow_up(tool, digest, shift_id, deadline):
    return dict(
        id=work_id(tool, digest),
        kind="concern",
        opened=shift_id,
        due=deadline,
        detail=tool + " / " + FOLLOW_UP[tool],
        origin_digest=digest,
    )


def open_study_tasks(records, shift):
    # Older versions can remain open even when their analysis has been replaced.
    active = set(shift["open"])
    owners = {}
    for row in records["commitments"]:
        if row["id"] not in active or row.get("kind") != "concern" or not row.get("origin_digest"):
            continue
        for name, label in FOLLOW_UP.items():
            if row["detail"] == name + " / " + label and row["id"] == work_id(name, row["origin_digest"]):
                owners[row["id"]] = name
    return owners


def work_state(records, shift, tool, digest, assessment=None):
    if tool not in FOLLOW_UP:
        return "training", None, None
    key = work_id(tool, digest)
    row = next((c for c in records["commitments"] if c["id"] == key), None)
    if row is None:
        return "available", None, None
    if (
        row.get("origin_digest") != digest
        or row.get("kind") != "concern"
        or row["detail"] != tool + " / " + FOLLOW_UP[tool]
    ):
        raise ValueError("Reconcile mismatched analysis tasks before continuing")
    shifts = {s["id"]: s for s in records["shifts"]}
    opening = shifts[row["opened"]]
    if assessment and datetime.fromisoformat(opening["time"]) < assessment:
        raise ValueError("Hand over the mail assessment after its cutoff")
    if key in shift["open"]:
        return "open", key, None
    settled = shift["settled"].get(key)
    if not settled:
        raise ValueError("Analysis has no matching resolution")
    resolution = {r["item"]: r for r in shifts[settled]["resolutions"]}[key]
    evidence = [p for p in records["evidence"] if p["id"] in resolution["refs"]]
    if any(
        datetime.fromisoformat(p["received"]) < datetime.fromisoformat(opening["time"]) for p in evidence
    ):
        raise ValueError("Verify the proof receipt against the analysis handover time")
    # ShiftTrace has already verified the receipt times and linkage to this exact task.
    proof = checksum(dict(task=row, shift=settled, resolution=resolution, evidence=evidence))
    return "resolved", key, dict(digest=proof, resolved_at=shifts[settled]["time"])


def run_basis(rules):
    return checksum(
        [
            (r["profile"], r["name"], [(i["at"], i["alerts"], i["execution"]) for i in r["runs"]])
            for r in rules
        ]
    )


def receipt_basis(case):
    return checksum(
        dict(
            start=case.start.isoformat(),
            end=case.end.isoformat(),
            evidence=[
                e.model_dump(mode="json")
                for e in case.evidence
                if e.received <= case.as_of and e.start < case.end and e.end > case.start
            ],
        )
    )


def observe(case):
    """Use neutral observations only. Deduplicate events across overlapping receipts."""
    seen = {}
    for receipt in case.evidence:
        if receipt.received > case.as_of:
            continue
        for event in receipt.events:
            if case.start <= event.time < case.end:
                seen[receipt.source, event.id] = (event.time, receipt.source, event.id, event.action)
    if not 1 <= len(seen) <= 100:
        raise ValueError("Choose an investigation with 1–100 in-window, received events for practice")
    return [
        dict(
            id=f"O{i}",
            time=at.isoformat(),
            source=source,
            observation=f"Recorded action · {action}",
            zh_hk=f"已記錄動作 · {action}",
        )
        for i, (at, source, _, action) in enumerate(sorted(seen.values()), 1)
    ]


def mailbox_summary(c, result, review, proof):
    if c.mailbox != review.subject or c.start >= review.end or c.end <= review.start:
        raise ValueError("Use the same mailbox and an overlapping investigation interval")
    if c.as_of > review.as_of:
        raise ValueError("Advance the review cutoff before linking this ExposureLedger assessment")
    # Corroboration requires a separate received trace with the same ID and instant.
    receipts = {}
    for r in review.evidence:
        if r.source == "mail" and r.received <= review.as_of:
            for event in r.events:
                if event.action == "forwarded" and review.start <= event.time < review.end:
                    receipts.setdefault((event.id, event.time), set()).add(r.id)
    traces = {t.id: t for t in c.traces}
    domains = {}
    deliveries = {}
    matched = set()
    linked_receipts = set()
    rows = []
    for row in result["ledger"]:
        if not row["in_window"]:
            continue
        verified = set()
        for route in row["routes"]:
            if route["outcome"] != "confirmed" or not route["external"]:
                continue
            for ref in route["traces"]:
                t = traces[ref]
                if t.result != "delivered":
                    continue
                domains.setdefault(t.destination.split("@")[-1], set()).add(row["id"])
                # Keep the transport clock distinct from the time the mailbox received the message.
                deliveries[ref] = dict(
                    trace=ref,
                    message=row["id"],
                    time=t.time.isoformat(),
                    domain=t.destination.split("@")[-1],
                )
                if (ref, t.time) in receipts:
                    matched.add(ref)
                    linked_receipts.update(receipts[ref, t.time])
                    verified.add(ref)
        rows.append(
            dict(
                id=row["id"],
                time=row["time"],
                outcome=row["outcome"],
                linked=sorted(verified),
                reasons=sorted({r["reason"] for r in row["routes"]}),
            )
        )
    rows.sort(
        key=lambda r: (
            ("confirmed", "unknown", "potential", "blocked", "local", "outside").index(r["outcome"]),
            r["time"],
            r["id"],
        )
    )
    # The standalone ledger also counts out-of-window messages as outside.
    counts = dict(result["counts"], outside=sum(r["outcome"] == "outside" for r in rows))
    context = MailContext(
        digest=checksum(c.model_dump(mode="json")),
        as_of=c.as_of,
        confirmed=counts["confirmed"],
        potential=counts["potential"],
        unknown=counts["unknown"],
        unmatched=len(result["unmatched"]),
        complete=c.history_complete,
        proof=proof,
    )
    return dict(
        counts=counts,
        received=result["received"],
        unmatched=context.unmatched,
        complete=c.history_complete,
        rows=rows,
        deliveries=list(deliveries.values()),
        corroborated=len(matched),
        receipts=sorted(linked_receipts),
        domains=[dict(domain=d, delivered=len(ids)) for d, ids in sorted(domains.items())],
        start=c.start.isoformat(),
        end=c.end.isoformat(),
        at=c.as_of.isoformat(),
        attention=context.hold,
    ), context


def network_summary(c, result, mail):
    intel = c.indicator
    direct = []
    if mail and intel.kind == "domain":
        direct = [d for d in mail["domains"] if d["domain"] == intel.value]
    return dict(
        indicator=intel.model_dump(mode="json"),
        days=c.review_days,
        at=c.as_of.isoformat(),
        attention=bool(result["flags"]),
        domain_deliveries=sum(d["delivered"] for d in direct),
        assets=result["assets"][:12],
        apps=result["apps"][:12],
        exceptions=len(result["conflicts"]),
        shared=len(result["shared"]),
        **{
            k: result[k]
            for k in (
                "flags",
                "allowed",
                "denied",
                "unknown",
                "critical_assets",
                "history_complete",
                "review",
                "state",
                "start",
                "end",
            )
        },
    )


def telemetry_summary(c, result, native):
    # A displayed/generated detection label is not a rule ID. Show only unambiguous explicit matches.
    ids = [r.get("rule_id") for r in [native, *native.get("related_rules", [])]]
    link = {r.id: ids.index(r.id) for r in c.rules if ids.count(r.id) == 1}
    blocked = result["scenario"]["unavailable"]
    gaps = [
        dict(
            rule=x["rule"],
            asset=x["asset"],
            codes=sorted(
                {code for fail in x["failed"] for need in fail["needs"] for code in need["codes"]}
            ),
        )
        for x in blocked
    ]
    gaps.sort(key=lambda r: r["rule"] not in link)

    def costs(row):
        return dict(
            cost=row["cost_cents"],
            coverage=row["coverage"],
            lost=row.get("lost", 0),
            critical=row.get("critical_lost", 0),
            savings=row.get("savings_cents", 0),
            passes=row.get("passes", True),
        )

    return dict(
        at=c.as_of.isoformat(),
        links=link,
        missing=len(gaps),
        gaps=gaps[:15],
        linked_gaps=len({x["rule"] for x in gaps if x["rule"] in link}),
        attention=not result["scenario"]["passes"] or bool(result["scenario"]["lost"]),
        scenario=costs(result["scenario"]),
        baseline=costs(result["baseline"]),
        alternative=costs(result["alternative"]),
        search=result["search"],
        levels=result["scenario"]["levels"],
    )


def capacity_summary(c, result, rules):
    def stats(r):
        return {
            k: r[k]
            for k in (
                "arrivals",
                "completed",
                "backlog",
                "breached",
                "decided",
                "breach_percent",
                "p95_minutes",
                "states",
                "meets_target",
            )
        }

    early, late = c.shifts[0].start, c.shifts[-1].end
    observed = [
        i["alerts"] for r in rules for i in r["runs"] if early <= datetime.fromisoformat(i["at"]) < late
    ]
    return dict(
        at=late.isoformat(),
        start=early.isoformat(),
        scenario=stats(result["scenario"]),
        baseline=stats(result["baseline"]),
        offers=result["offers"],
        suggestion=result["suggestion"],
        attention=not result["scenario"]["meets_target"],
        observed=sum(x or 0 for x in observed),
        missing=observed.count(None),
        executions=len(observed),
        rosters=[
            dict(id=s.id, **c.scenario.staffing.get(s.id, s).model_dump(include={"l1", "l2"}))
            for s in c.shifts
        ],
    )


def practice_summary(c, result):
    return dict(
        at=c.evidence[-1].time.isoformat(),
        phase=result["phase"],
        cue=result["cue"],
        totals=result["totals"],
        pairs=result["pairs"],
        attention=False,
        evidence=[e.model_dump(mode="json") for e in c.evidence],
        responses=[t.model_dump(mode="json") for t in c.trials] if len(c.trials) == 1 else [],
    )


def study_views(w, review, shift, rules, records):
    views = {}
    mail = None
    if set(w.studies) - set(STUDIES):
        raise ValueError("Unknown analysis")
    for name in STUDIES:
        link = w.studies.get(name)
        if link is None:
            continue
        data = link.packet
        if check_study(data, *scope(w)) != name:
            raise ValueError("Check analysis identity")
        engine = ENGINES[name]
        if set(link.imports) - set(engine.IMPORTS) or (link.origin == "rows") != bool(link.imports):
            raise ValueError("Unsupported analysis table")
        for table, audit in link.imports.items():
            if (
                audit.profile not in PROFILES
                or set(audit.mapping) != set(engine.IMPORTS[table]["fields"])
                or any(not value.strip() for value in audit.mapping.values())
                or len(set(audit.mapping.values())) != len(audit.mapping)
                or not isinstance(data["case"].get(table), list)
                or len(data["case"][table]) != audit.rows
            ):
                raise ValueError("Check table mapping, profile and row count against the linked input")
        basis = None
        if link.origin == "runs" and name == queue.NAME:
            basis = run_basis(rules)
        elif link.origin == "receipts" and name == training.NAME:
            basis = receipt_basis(review)
        elif link.origin not in ("file", "rows"):
            raise ValueError("Check the origin of the linked analysis")
        if (basis is None) != (link.basis is None):
            raise ValueError("Missing or unexpected analysis basis")
        case = engine.Case.model_validate(data["case"])
        result = engine.analyze(data["case"])
        assessment = case.as_of if name == exposure.NAME else None
        work, task, proof = work_state(records, shift, name, data["sha256"], assessment)
        if name == exposure.NAME:
            summary, mail = mailbox_summary(case, result, review, proof)
        elif name == impact.NAME:
            summary = network_summary(case, result, views.get(exposure.NAME))
        elif name == sight.NAME:
            summary = telemetry_summary(case, result, w.detection)
        elif name == queue.NAME:
            summary = capacity_summary(case, result, rules)
        else:
            summary = practice_summary(case, result)
        views[name] = dict(
            tool=name,
            case_id=case.case_id,
            profile=case.profile,
            profiles=sorted({case.profile} | {a.profile for a in link.imports.values()}),
            digest=data["sha256"],
            work=work,
            task=task,
            origin=link.origin,
            stale=link.basis != basis,
            imports={k: v.model_dump() for k, v in link.imports.items()},
            metrics=result["metrics"],
            **summary,
        )
    return views, mail
