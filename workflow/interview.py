"""Fixed interview exercise. No user-supplied case or free text enters these projections."""

from copy import deepcopy
from functools import lru_cache
from itertools import product
from pathlib import Path
from typing import Literal

from formats import PROFILES, Strict
from reporting import Options
from .actions import Acknowledge, Handover, Resolve, change
from .brief import GATES
from .core import analyze, make_stage, replay, stamp, unpack
from .study_actions import Capacity, Plan
from .upstream.secondlook import engine as training

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "workflow_samples/05-soc.json"
PORTABLE = ROOT / "samples/workflow/ClosureLens-Interview.html"
# A replacement sample (even one with an internally valid checksum) needs a new editorial review.
REVISION = "439a749b2d63d54c057fb85efd975972465d29e6d10f4244ee9ae4a74ce01635"


class InterviewOptions(Options):
    audience: Literal["full"] = "full"


class InterviewReport(Strict):
    stage: Literal[
        "base", "mail-sent", "mail-accepted", "mail-proof", "both-sent", "both-accepted", "both-proof"
    ]
    options: InterviewOptions


def pick(row, *keys):
    return {key: row[key] for key in keys}


def exercise():
    snapshot = unpack(SAMPLE.read_text(encoding="utf8"))
    if snapshot.sha256 != REVISION:
        raise ValueError("Review the synthetic interview fixture before use")
    return analyze(snapshot.workspace)


def export_rows(profile, row):
    if profile == "qradar":
        return {"events": [row]}
    if profile == "sentinel":
        return {"tables": [{"columns": list(row), "rows": [list(row.values())]}]}
    if profile == "splunk":
        return {"results": [row]}
    if profile in ("elastic", "opensearch", "wazuh"):
        return {"hits": {"total": 1, "hits": [{"_source": row}]}}
    if profile in ("graylog", "sumo"):
        return {"messages": [{"map" if profile == "sumo" else "message": row}]}
    return [row]


def profiles(base):
    """Replay one reference event across parsers, holding the rule and execution history fixed."""
    event = base.view["rules"][0]["timeline"][0]
    rule = dict(base.workspace.detection)
    del rule["related_rules"]
    result = []
    for profile, (name, _) in PROFILES.items():
        time, ingest = replay.PROFILES.get(profile, ("occurred_at", "indexed_at"))
        mapping = dict(time=time, ingested=ingest) if profile == "custom" else {}
        row = {
            time: event["time"],
            ingest: event["ingested"],
            **pick(event, "id", "available"),
            **rule["match"],
        }
        data = dict(rule, profile=profile, source=name, mapping=mapping, rows=export_rows(profile, row))
        out = make_stage(data)
        audit = out["import_audit"]
        if out["timeline"] != [event] or audit["warnings"] or not audit["complete"]:
            raise ValueError(f"Review the interview clock mapping for {name}")
        result.append(
            dict(
                id=profile,
                name=name,
                mapping=pick(audit["mapping"], "time", "ingested"),
                late=sum(bool(r["late"]) for r in out["runs"]),
                matches=[c["matches"] for c in out["comparison"]],
            )
        )
    return result


def rules(view):
    """Join replay and review on profile, event ID and normalized event time, never on list order."""
    result = []
    for rule in view["rules"]:
        event = rule["timeline"][0]
        (receipt,) = [
            r
            for r in view["evidence"]
            if r["profile"] == rule["profile"]
            and any(x["id"] == event["id"] and stamp(x["time"]) == stamp(event["time"]) for x in r["rows"])
        ]
        (claim,) = [c for c in view["claims"] if receipt["id"] in c["refs"]]
        (before,) = [c for c in view["before"] if c["id"] == claim["id"]]
        result.append(
            dict(
                **pick(rule, "name", "profile", "comparison", "timeline"),
                mapping=pick(rule["mapping"], "time", "ingested"),
                label=PROFILES[rule["profile"]][0],
                runs=[pick(run, "at", "alerts", "prediction", "trial") for run in rule["runs"]],
                receipt=pick(receipt, "id", "status", "received"),
                claim=pick(claim, "id", "expected", "source"),
                review=[pick(c, "observed", "result", "evidence") for c in (before, claim)],
            )
        )
    return result


def mail(base):
    ledger = base.view["studies"]["ExposureLedger"]
    traces = base.workspace.studies["ExposureLedger"].packet["case"]["traces"]
    deliveries = []
    for row in ledger["rows"]:
        if row["outcome"] == "confirmed":
            (trace,) = [t for t in traces if t["message"] == row["id"] and t["result"] == "delivered"]
            deliveries.append(
                dict(
                    message=row["id"],
                    linked=trace["id"] in row["linked"],
                    **pick(trace, "id", "time", "revision", "action"),
                )
            )
    return dict(**pick(ledger, "counts", "receipts", "received"), deliveries=deliveries)


def forecast(base, tool, **update):
    plan = Plan(kind="plan", confirmed=True, update=dict(tool=tool, **update))
    return analyze(change(base, plan)).view["studies"][tool]


def network(base):
    impact = base.view["studies"]["BlockImpact"]
    if not any(
        domain["domain"] == impact["indicator"]["value"] and domain["delivered"]
        for domain in base.view["studies"]["ExposureLedger"]["domains"]
    ):
        raise ValueError("Expected an exact destination from the ledger")
    later = forecast(base, "BlockImpact", review_days=3)
    return dict(
        domain=impact["indicator"]["value"],
        expires=impact["indicator"]["expires"],
        **pick(impact, "assets", "allowed", "apps", "domain_deliveries"),
        windows=[pick(x, "state", "review", "exceptions", "days") for x in (impact, later)],
    )


def retention(base):
    results = []
    for days in (7, 30, 90):
        x = forecast(base, "SightImpact", source="Identity", days=days, sample=100)
        results.append(
            dict(
                days=days,
                gaps=sorted({r["rule"] for r in x["gaps"] if r["rule"] in x["links"]}),
                **pick(x["scenario"], "coverage", "lost", "critical", "savings", "passes"),
            )
        )
    return results


def workload(base):
    def run(l2):
        capacity = Capacity(
            kind="capacity",
            confirmed=True,
            l1=1,
            l2=l2,
            minutes=10,
            l2_minutes=5,
            horizon=30,
            sla=20,
            severity="high",
        )
        x = analyze(change(base, capacity)).view["studies"]["QueueTwin"]
        return dict(l2=l2, **x["scenario"])

    return dict(surge=base.view["studies"]["QueueTwin"]["scenario"], runs=[run(0), run(1)])


def practice(base):
    # Only the two categorical choices vary. Never present the sample's confidence or citations as the user's.
    data = deepcopy(base.workspace.studies["SecondLook"].packet["case"])
    pairs = {}
    for first, second in product(training.CHOICES, repeat=2):
        data["trials"][0]["first"]["choice"] = first
        data["trials"][0]["second"]["choice"] = second
        pair = training.analyze(data)["pairs"][0]
        pairs[f"{first}-{second}"] = pick(pair, "changed", "eligible", "toward", "away")
    return dict(
        pairs=pairs,
        cue=base.view["studies"]["SecondLook"]["cue"],
        observations=[pick(o, "id", "time", "source") for o in data["evidence"]],
    )


@lru_cache(maxsize=1)
def stages():
    """Real transitions from two independent copies of the same published, synthetic starting point."""
    base = exercise()
    views = {"base": base.view}
    for branch, studies in (("mail", ["ExposureLedger"]), ("both", ["ExposureLedger", "BlockImpact"])):
        send = Handover(
            kind="handover",
            studies=studies,
            owner="Gold",
            at="2026-12-01T21:00:00Z",
            due="2026-12-02T03:00:00Z",
            shift_id="S2",
            confirmed=True,
            note="Reconcile the selected follow-ups. Keep the review open.",
        )
        sent = analyze(change(base, send))
        accepted = analyze(change(sent, Acknowledge(kind="acknowledge", owner="Gold")))
        proof = Resolve(
            kind="resolve",
            owner="Gold",
            shift_id="S3",
            at="2026-12-01T21:30:00Z",
            items=[accepted.view["studies"]["ExposureLedger"]["task"]],
            source="Mail transport",
            proof_id="TRACE-REVIEW",
            event="2026-12-01T21:05:00Z",
            received="2026-12-01T21:15:00Z",
            reason="The transport team reconciled the ledger against the recorded traces.",
        )
        resolved = analyze(change(accepted, proof))
        views.update(
            {
                f"{branch}-sent": sent.view,
                f"{branch}-accepted": accepted.view,
                f"{branch}-proof": resolved.view,
            }
        )
    return views


@lru_cache(maxsize=1)
def story():
    base = exercise()
    v = base.view
    views = stages()
    return dict(
        **pick(v, "case_id", "reviewed", "as_of", "metrics"),
        profiles=profiles(base),
        rules=rules(v),
        mail=mail(base),
        network=network(base),
        retention=retention(base),
        workload=workload(base),
        practice=practice(base),
        gates=[GATES[key] for key in v["failed"]],
        due=views["both-sent"]["tasks"][0]["due"],
        stages={
            key: dict(
                **pick(row, "owner", "shift_id", "shift_as_of", "acknowledged", "can_approve"),
                **pick(row["metrics"], "open", "failed", "study_work"),
            )
            for key, row in views.items()
        },
    )
