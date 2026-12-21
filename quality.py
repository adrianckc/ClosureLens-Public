"""Evidence gates, time-bounded gap attestations, and independent decision history."""

from datetime import datetime
from typing import Literal
from pydantic import AwareDatetime, Field, model_validator
from formats import Strict, digest


class Gap(Strict):
    schema_version: Literal["1.0"] = "1.0"
    finding_id: str = Field(min_length=1)
    case_id: str
    type: Literal["telemetry_gap"]
    source: str
    start: AwareDatetime
    end: AwareDatetime
    confirmed_at: AwareDatetime
    status: Literal["confirmed"]
    evidence_refs: list[str] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def scoped(self):
        if (
            self.start >= self.end
            or self.end > self.confirmed_at
            or not all(s.strip() for s in self.evidence_refs)
        ):
            raise ValueError("Supply a bounded, independently confirmed gap with evidence")
        return self


class Statement(Strict):
    claim_id: str
    count: int = Field(ge=0, strict=True)
    origin: Literal["analyst", "model"] = "analyst"


class Decision(Strict):
    reviewer: str = Field(min_length=1, max_length=80)
    at: AwareDatetime
    reason: str = Field(min_length=1, max_length=600)
    action: Literal["approve", "return", "escalate"]
    fingerprint: str = Field(pattern="^[a-f0-9]{64}$")
    previous: str = Field(pattern="^[a-f0-9]{64}$")


def merge_gaps(c, source, when, missing):
    items = [(datetime.fromisoformat(a), datetime.fromisoformat(b)) for a, b in missing]
    for finding in c.confirmed_gaps:
        if finding.source == source and finding.confirmed_at <= when:
            items.append((max(c.start, finding.start), min(c.end, finding.end)))
    out = []
    for a, b in sorted(items):
        if out and out[-1][1] >= a:
            out[-1][1] = max(b, out[-1][1])
        else:
            out.append([a, b])
    return [[a.isoformat(), b.isoformat()] for a, b in out]


def audit(c, when, coverage, claims, checks, grouped, blockers):
    duration = (c.end - c.start).total_seconds()
    sources = []
    for name, intervals in coverage.items():
        missing = sum(
            (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() for a, b in intervals
        )
        sources.append(
            dict(
                source=name,
                coverage_pct=min(99.99, round(100 * (1 - missing / duration), 2)) if intervals else 100,
                evidence=[r.id for r in grouped[name]],
                profiles=sorted({r.profile for r in grouped[name]}),
                gaps=intervals,
                complete=not intervals,
                confirmed=[
                    r.finding_id for r in c.confirmed_gaps if r.source == name and r.confirmed_at <= when
                ],
            )
        )
    observed = {(x["source"], x["action"]) for x in claims}
    missing = [list(item) for item in sorted(checks - observed)]
    by_id = {x["id"]: x for x in claims}
    statements = []
    for s in c.statements:
        claim = by_id.get(s.claim_id)
        state = (
            "UNLINKED"
            if not claim
            else "COUNT_MISMATCH"
            if s.count != claim["expected"]
            else claim["result"]
        )
        statements.append(dict(claim_id=s.claim_id, count=s.count, origin=s.origin, result=state))
        if state != "SUPPORTED":
            blockers.append(f"Draft statement · {s.claim_id} · {state}")
    reasons = {
        "REQUIRED": not missing,
        "COVERAGE": all(x["complete"] for x in sources),
        "CLAIMS": all(x["result"] == "SUPPORTED" for x in claims),
        "CITATIONS": all(x["citations_ok"] for x in claims),
        "OBSERVED": not any(x["observed"] and (x["source"], x["action"]) in checks for x in claims),
        "UNRESOLVED": not c.unresolved,
        "DRAFT": all(x["result"] == "SUPPORTED" for x in statements),
    }
    # The score describes job completeness, while every unmet gate blocks approval.
    parts = [
        (30, sum(x["result"] == "SUPPORTED" for x in claims), len(claims)),
        (30, sum(x["complete"] for x in sources), len(sources)),
        (20, sum(x["citations_ok"] for x in claims), len(claims)),
        (20, len(checks) - len(missing), len(checks)),
    ]
    score = round(sum(weight * n / d for weight, n, d in parts), 1)
    return dict(
        gates=reasons, quality=score, sources=sources, missing_checks=missing, statements=statements
    )


def trail(c, result):
    fingerprint = digest(c.model_dump(mode="json", exclude={"decisions"}))
    previous = "0" * 64
    for i, d in enumerate(c.decisions):
        if d.previous != previous or (i and d.at < c.decisions[i - 1].at):
            raise ValueError("Invalid review chain or ordering")
        if not d.reason.strip() or not d.reviewer.strip():
            raise ValueError("Reviewer and rationale required")
        previous = digest(d.model_dump(mode="json"))
    last = c.decisions[-1] if c.decisions else None
    state = "pending"
    if last:
        if last.fingerprint != fingerprint:
            state = "stale"
        elif last.at < c.as_of:
            raise ValueError("Review must follow the evidence snapshot")
        elif last.action == "approve" and (
            result["blockers"]
            or not all(result["gates"].values())
            or not c.investigator.strip()
            or last.reviewer.strip().casefold() == c.investigator.strip().casefold()
        ):
            raise ValueError("Approval requires all gates and a different named reviewer")
        else:
            state = last.action
    return dict(fingerprint=fingerprint, head=previous, state=state, decisions=len(c.decisions))


def detection_context(c):
    if c.detection is None:
        return []
    report = c.detection
    linked = {}
    for item in c.evidence:
        if item.received <= c.as_of:
            for e in item.events:
                if c.start <= e.time < c.end:
                    sources = linked.setdefault((e.id, e.time), {})
                    sources.setdefault(item.source, set()).add(item.id)
    result = []
    for idx, entry in enumerate([report, *report.get("related_replays", [])]):
        if (
            not isinstance(entry, dict)
            or entry.get("case_id") != c.case_id
            or entry.get("tool") != "MissedSignal"
            or type(entry.get("version")) is not int
            or entry.get("version") != 1
        ):
            raise ValueError("Expected a matching MissedSignal v1 finding")
        if not isinstance(entry.get("timeline", []), list) or not isinstance(
            entry.get("profile", "unknown"), str
        ):
            raise ValueError("Invalid detection timeline or profile")
        times = {}
        for event in entry.get("timeline", []):
            if not isinstance(event, dict) or not isinstance(event.get("id"), str) or event["id"] in times:
                raise ValueError("Invalid or duplicate detection event")
            if not isinstance(event.get("time"), str):
                raise ValueError("Invalid detection timestamp")
            t = datetime.fromisoformat(event["time"].replace("Z", "+00:00"))
            if t.tzinfo is None:
                raise ValueError("Detection clocks require an offset")
            times[event["id"]] = t
        runs = entry["runs"]
        if not isinstance(runs, list) or not runs or len(runs) > 500:
            raise ValueError("Missing or excessive detection runs")
        audit = entry.get("import_audit", {})
        if not isinstance(audit, dict) or not isinstance(audit.get("warnings", []), list):
            raise ValueError("Invalid import audit")
        generated = audit.get("generated_ids")
        if generated is not None and (type(generated) is not int or generated < 0):
            raise ValueError("Invalid generated ID count")
        for i, row in enumerate(runs):
            if (
                not isinstance(row, dict)
                or not isinstance(row.get("result"), str)
                or not row["result"].strip()
            ):
                raise ValueError("Invalid detection run")
            late = row.get("late", [])
            if (
                not isinstance(late, list)
                or any(not isinstance(x, str) or not x.strip() for x in late)
                or len(late) != len(set(late))
            ):
                raise ValueError("Invalid late references")
            matches = []
            ambiguous = []
            if generated == 0:
                for key in late:
                    sources = linked.get((key, times.get(key)), {})
                    if len(sources) == 1:
                        matches.append(dict(event=key, refs=sorted(next(iter(sources.values())))))
                    elif sources:
                        ambiguous.append(key)
            result.append(
                dict(
                    rule=idx + 1,
                    run=i + 1,
                    profile=entry.get("profile", "unknown"),
                    outcome=row["result"],
                    late_matches=matches,
                    ambiguous_events=ambiguous,
                    complete=audit.get("complete") is True,
                    warnings=len(audit.get("warnings", [])),
                    attested_digest=report.get("input_sha256"),
                )
            )
    return result
