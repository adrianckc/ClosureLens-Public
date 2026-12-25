"""Evidence gates, time-bounded gap attestations, and independent decision history."""

import json
import re
import unicodedata
from datetime import UTC, datetime
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


def digest(value):
    """Preserve the v1 snapshot serialization without importing export adapters."""
    return sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


# Printable Default_Ignorable_Code_Point letters/marks (Unicode 16.0,
# DerivedCoreProperties.txt) plus Braille blank. Never rewrite stored identifiers.
_BLANK_GLYPHS = re.compile(
    r"[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180d\u180f"
    r"\u2800\u3164\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]"
)


def checked_id(value):
    # Never trim an identifier into a different event or silently merge records.
    if not value or value != value.strip() or not value.isprintable():
        raise ValueError("Use a visible identifier without surrounding whitespace or control characters")
    # Non-empty, trimmed printable ASCII already contains a visible character.
    if not value.isascii() and not any(
        unicodedata.category(ch)[0] in "LNPS" for ch in _BLANK_GLYPHS.sub("", value)
    ):
        raise ValueError("Include a visible base character in the identifier")
    return value


Identifier = Annotated[str, Field(min_length=1), AfterValidator(checked_id)]


class Gap(Strict):
    schema_version: Literal["1.0"] = "1.0"
    finding_id: Identifier
    case_id: str
    type: Literal["telemetry_gap"]
    source: str
    start: AwareDatetime
    end: AwareDatetime
    confirmed_at: AwareDatetime
    status: Literal["confirmed"]
    evidence_refs: list[Identifier] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def scoped(self):
        if (
            self.start >= self.end
            or self.end > self.confirmed_at
            or len(set(self.evidence_refs)) != len(self.evidence_refs)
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


def reviewer_key(value):
    """Compare self-declared labels without modifying signed-off display text or hashes."""
    folded = unicodedata.normalize("NFKC", _BLANK_GLYPHS.sub("", value)).casefold()
    visible = "".join(ch for ch in folded if unicodedata.category(ch)[0] != "C" or ch.isspace())
    if not any(ch.isalnum() for ch in visible):
        return ""
    return " ".join(visible.split())


def trail(c, result):
    # Preserve the historical snapshot. Future records can prevent a new approval
    # without leaking their contents into the earlier verdict or coverage.
    holds = dict(
        receipts=sum(e.received > c.as_of and e.start < c.end and e.end > c.start for e in c.evidence),
        gaps=sum(g.confirmed_at > c.as_of for g in c.confirmed_gaps),
    )
    fingerprint = digest(c.model_dump(mode="json", exclude={"decisions"}))
    previous = "0" * 64
    for i, d in enumerate(c.decisions):
        if d.previous != previous or (i and d.at < c.decisions[i - 1].at):
            raise ValueError("Invalid review chain or ordering")
        if not reviewer_key(d.reason) or not reviewer_key(d.reviewer):
            raise ValueError("Reviewer and rationale required")
        previous = digest(d.model_dump(mode="json"))
    last = c.decisions[-1] if c.decisions else None
    state = "pending"
    if last:
        if last.fingerprint != fingerprint:
            state = "stale"
        elif last.at < c.as_of:
            raise ValueError("Review must follow the evidence snapshot")
        elif last.action == "approve" and any(holds.values()):
            raise ValueError("Advance the cutoff and review the pending evidence or gap first")
        elif last.action == "approve" and (
            result["blockers"]
            or not all(result["gates"].values())
            or not reviewer_key(c.investigator)
            or reviewer_key(last.reviewer) == reviewer_key(c.investigator)
        ):
            raise ValueError("Approval requires all gates and a different named reviewer")
        else:
            state = last.action
    return dict(
        fingerprint=fingerprint, head=previous, state=state, decisions=len(c.decisions), holds=holds
    )


def utc_text(at):
    return at.astimezone(UTC).isoformat().replace("+00:00", "Z")


def evidence_trace(c, snapshot, citation_intervals):
    """Build an unmasked, local audit index. Positions refer only to this result."""
    receipts = []
    observations = {}
    rows = 0
    for rec in sorted(c.evidence, key=lambda e: (e.received, e.id)):
        if rec.received > c.as_of or rec.start >= c.end or rec.end <= c.start:
            continue
        ref = len(receipts)
        receipts.append(
            dict(
                id=rec.id,
                source=rec.source,
                profile=rec.profile,
                status=rec.status,
                start=utc_text(rec.start),
                end=utc_text(rec.end),
                received=utc_text(rec.received),
                late=rec.received > c.reviewed,
                import_hash=rec.import_hash,
            )
        )
        for event in rec.events:
            if c.start <= event.time < c.end:
                rows += 1
                # Case validation already rejected disagreements on time or action.
                key = (rec.source, event.id)
                if key not in observations:
                    observations[key] = dict(
                        time=event.time.astimezone(UTC),
                        source=rec.source,
                        event=event.id,
                        action=event.action,
                        receipts=[],
                    )
                refs = observations[key]["receipts"]
                if not refs or refs[-1] != ref:
                    refs.append(ref)
    facts = sorted(observations.values(), key=lambda x: (x["time"], x["source"], x["event"]))
    for fact in facts:
        fact["time"] = utc_text(fact["time"])
    claims = snapshot["claims"]
    return dict(
        cutoff=utc_text(c.as_of),
        receipts=receipts,
        facts=facts,
        duplicate_rows=rows - len(facts),
        judgments=[
            dict(claim=x["id"], verdict=x["result"], cited=claim.refs)
            for claim, x in zip(c.claims, claims, strict=True)
        ],
        missing=dict(
            checks=snapshot["missing_checks"],
            intervals={k: v for k, v in snapshot["coverage"].items() if v},
            citation_intervals={
                claim_id: [[utc_text(datetime.fromisoformat(point)) for point in pair] for pair in holes]
                for claim_id, holes in citation_intervals.items()
            },
            invalid_refs={x["id"]: x["invalid"] for x in claims if x["invalid"]},
            uncited={x["id"]: x["uncited"] for x in claims if x["uncited"]},
        ),
    )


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
