"""Time-bounded review for a single scoped subject. No automatic closure."""

from collections import defaultdict
from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from .quality import (
    Decision,
    Gap,
    Identifier,
    Statement,
    Strict,
    audit,
    detection_context,
    evidence_trace,
    merge_gaps,
    trail,
)

NAME = "ClosureLens"
RELEASE = "2.1.0rc1"

# Format labels only. Export readers and their field maps stay in the host.
PROFILE_NAMES = frozenset(
    {
        "qradar",
        "sentinel",
        "splunk",
        "elastic",
        "opensearch",
        "wazuh",
        "chronicle",
        "arcsight",
        "graylog",
        "sumo",
        "generic",
        "custom",
    }
)

POLICIES = {
    "suspicious-login": {"authentication": "success", "mfa": "denied"},
    "brute-force": {"authentication": "success", "lockout": "locked"},
    "phishing": {"mail": "delivered", "web": "clicked"},
    "inbox-rule": {"mailbox": "forward", "mail": "forwarded"},
    "privilege-change": {"directory": "granted", "authentication": "success"},
    "endpoint-alert": {"endpoint": "executed", "network": "connected"},
    "data-transfer": {"storage": "downloaded", "network": "uploaded"},
    "token-abuse": {"oauth": "granted", "authentication": "success"},
    "remote-access": {"vpn": "connected", "authentication": "success"},
    "malicious-link": {"web": "clicked", "endpoint": "executed"},
    "cloud-change": {"cloud": "modified", "directory": "granted"},
    "mfa-fatigue": {"mfa": "approved", "authentication": "success"},
}
VOCABULARY = {
    "authentication": {"success", "failure"},
    "mfa": {"approved", "denied", "timeout"},
    "lockout": {"locked", "unlocked"},
    "mail": {"delivered", "blocked", "quarantined", "forwarded"},
    "mailbox": {"forward", "delete", "move"},
    "directory": {"granted", "revoked"},
    "endpoint": {"executed", "isolated", "blocked"},
    "network": {"connected", "uploaded", "blocked"},
    "storage": {"downloaded", "denied"},
    "oauth": {"granted", "revoked"},
    "vpn": {"connected", "denied"},
    "cloud": {"modified", "denied"},
    "web": {"clicked", "blocked"},
}


class Event(Strict):
    id: Identifier
    time: AwareDatetime
    action: str = Field(min_length=1)


class Evidence(Strict):
    profile: str = "generic"
    import_hash: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")
    id: Identifier
    source: str = Field(min_length=1)
    start: AwareDatetime
    end: AwareDatetime
    received: AwareDatetime
    status: Literal["complete", "partial", "failed", "truncated", "unavailable"]
    events: list[Event]

    @model_validator(mode="after")
    def validate_times(self):
        if self.profile not in PROFILE_NAMES:
            raise ValueError("Unknown evidence profile")
        if not self.start < self.end <= self.received:
            raise ValueError("Evidence requires start < end <= received")
        if self.status in ("failed", "unavailable") and self.events:
            raise ValueError("Failed queries cannot supply events")
        if any(not self.start <= e.time < self.end for e in self.events):
            raise ValueError("Event outside evidence coverage")
        return self


class Claim(Strict):
    id: Identifier
    source: str = Field(min_length=1)
    action: str = Field(min_length=1)
    count: int = Field(ge=0, strict=True)
    refs: list[str]


class MailProof(Strict):
    digest: str = Field(pattern="^[a-f0-9]{64}$")
    resolved_at: AwareDatetime


class MailContext(Strict):
    """An attached ExposureLedger assessment never counts as an independent receipt."""

    digest: str = Field(pattern="^[a-f0-9]{64}$")
    as_of: AwareDatetime
    confirmed: int = Field(ge=0, strict=True)
    potential: int = Field(ge=0, strict=True)
    unknown: int = Field(ge=0, strict=True)
    unmatched: int = Field(ge=0, strict=True)
    complete: bool = Field(strict=True)
    proof: MailProof | None = None

    @model_validator(mode="after")
    def verify_resolution(self):
        if self.proof and self.proof.resolved_at < self.as_of:
            raise ValueError("The delivery assessment must precede its resolution")
        return self

    @property
    def hold(self):
        return self.needs_proof()

    def needs_proof(self, at=None):
        unresolved = self.proof is None or (at is not None and self.proof.resolved_at > at)
        return unresolved and bool(
            self.confirmed or self.potential or self.unknown or self.unmatched or not self.complete
        )


class Case(Strict):
    case_id: Identifier
    subject: str = Field(min_length=1)
    policy: str
    investigator: str = Field(default="", max_length=80)
    confirmed_gaps: list[Gap] = Field(default_factory=list, max_length=200)
    decisions: list[Decision] = Field(default_factory=list, max_length=200)
    statements: list[Statement] = Field(default_factory=list, max_length=100)
    start: AwareDatetime
    end: AwareDatetime
    reviewed: AwareDatetime
    as_of: AwareDatetime
    evidence: list[Evidence] = Field(max_length=500)
    claims: list[Claim] = Field(min_length=1, max_length=100)
    additional_checks: dict[str, str] = Field(default_factory=dict)
    unresolved: list[str] = Field(default_factory=list)
    detection: dict | None = None
    mail_context: MailContext | None = Field(default=None, exclude_if=lambda x: x is None)

    @model_validator(mode="after")
    def validate_case(self):
        if self.policy not in POLICIES or not self.subject.strip() or not self.case_id.strip():
            raise ValueError("Choose a known policy, case and subject")
        if sum(len(e.events) for e in self.evidence) > 20000 or len(self.additional_checks) > 50:
            raise ValueError("Limit to 20,000 events and 50 extra checks")
        if len({f.finding_id for f in self.confirmed_gaps}) != len(self.confirmed_gaps):
            raise ValueError("Repeated gap reference")
        sources = {x.source for x in self.claims} | set(POLICIES[self.policy]) | set(self.additional_checks)
        for gap in self.confirmed_gaps:
            if (
                gap.case_id != self.case_id
                or gap.source not in sources
                or gap.start >= self.end
                or gap.end <= self.start
            ):
                raise ValueError("Gap must overlap this case, source and interval")
        if not self.start < self.end <= self.reviewed <= self.as_of:
            raise ValueError("Require start < end <= reviewed <= as_of")
        if self.mail_context and self.mail_context.as_of > self.as_of:
            raise ValueError("Advance the review cutoff before using this mailbox assessment")
        for items in (self.claims, self.evidence):
            if len({e.id for e in items}) != len(items):
                raise ValueError("Duplicate claim or evidence ID")
        seen = {}
        allowed = {k: set(v) for k, v in VOCABULARY.items()}
        for k, action in self.additional_checks.items():
            if k in allowed:
                if action not in allowed[k]:
                    raise ValueError("Unknown action for built-in source")
            else:
                allowed[k] = {action}
        for claim in self.claims:
            if len(claim.refs) != len(set(claim.refs)) or len(claim.refs) > 500:
                raise ValueError("Use distinct evidence references")
            if claim.action not in allowed.get(claim.source, set()):
                raise ValueError("Unrecognized claim source/action")
        for item in self.evidence:
            if item.source not in allowed:
                raise ValueError("Unrecognized evidence source")
            for event in item.events:
                if event.action not in allowed[item.source]:
                    raise ValueError("Normalize action before review")
                key = (item.source, event.id)
                if key in seen and seen[key] != event:
                    raise ValueError("Conflicting event ID")
                seen[key] = event
        if self.detection is not None:
            if (
                not isinstance(self.detection.get("related_replays", []), list)
                or len(self.detection.get("related_replays", [])) > 50
            ):
                raise ValueError("Invalid related replays")
            if (
                self.detection.get("case_id") != self.case_id
                or self.detection.get("tool") != "MissedSignal"
                or self.detection.get("version") != 1
                or not isinstance(self.detection.get("runs"), list)
                or not all(
                    isinstance(row, dict) and isinstance(row.get("result"), str)
                    for row in self.detection["runs"]
                )
            ):
                raise ValueError("Expected MissedSignal v1 report for this case")
        return self


def gaps(c, records):
    cursor = c.start
    missing = []
    for e in sorted(records, key=lambda x: x.start):
        if e.status != "complete":
            continue
        if e.start > cursor:
            missing.append([cursor.isoformat(), e.start.isoformat()])
        cursor = max(cursor, min(e.end, c.end))
    if cursor < c.end:
        missing.append([cursor.isoformat(), c.end.isoformat()])
    return missing


def assess(c, when, *, original=False, citation_intervals=None):
    grouped = defaultdict(list)
    for item in c.evidence:
        if item.received <= when and item.end > c.start and item.start < c.end:
            grouped[item.source].append(item)
    checks = set(POLICIES[c.policy].items()) | set(c.additional_checks.items())
    coverage = {
        key: merge_gaps(c, key, when, gaps(c, grouped[key]))
        for key in sorted({k for k, _ in checks} | {claim.source for claim in c.claims})
    }
    blockers = list(c.unresolved)
    # Evidence has a review cutoff. Follow-up proof arrives on the separate shift clock.
    if (
        c.mail_context
        and c.mail_context.as_of <= when
        and c.mail_context.needs_proof(when if original else None)
    ):
        blockers.append("ExposureLedger / verify external delivery and coverage with proof")
    results = []
    for claim in c.claims:
        records = grouped[claim.source]
        ids = sorted(
            {
                event.id
                for rec in records
                for event in rec.events
                if event.action == claim.action and c.start <= event.time < c.end
            }
        )
        requested = set(claim.refs)
        refs = [
            rec for rec in records if rec.id in requested and rec.status not in ("failed", "unavailable")
        ]
        cited = {
            event.id
            for rec in refs
            for event in rec.events
            if event.action == claim.action and c.start <= event.time < c.end
        }
        invalid = sorted(requested - {r.id for r in refs})
        missing_citations = gaps(c, refs)
        if citation_intervals is not None and missing_citations:
            citation_intervals[claim.id] = missing_citations
        citations_ok = not invalid and not missing_citations and set(ids) == cited
        if len(ids) > claim.count or (not coverage[claim.source] and len(ids) != claim.count):
            state = "CONTRADICTED"
        elif coverage[claim.source]:
            state = "INSUFFICIENT_EVIDENCE"
        elif not citations_ok:
            state = "CITATION_GAP"
        else:
            state = "SUPPORTED"
        if state != "SUPPORTED":
            blockers.append(f"{claim.id} · {state}")
        if ids and (claim.source, claim.action) in checks:
            blockers.append(f"Review observed {claim.source} / {claim.action}")
        results.append(
            dict(
                id=claim.id,
                source=claim.source,
                action=claim.action,
                expected=claim.count,
                observed=len(ids),
                events=ids,
                invalid=invalid,
                evidence=[x.id for x in records],
                result=state,
                citations_ok=citations_ok,
                uncited=sorted(set(ids) - cited),
            )
        )
    for key, action in sorted(checks):
        if not any(x.source == key and x.action == action for x in c.claims):
            blockers.append(f"Missing check · {key} / {action}")
    quality = audit(c, when, coverage, results, checks, grouped, blockers)
    return dict(
        mode="Review required" if blockers else "Ready for human review",
        blockers=blockers,
        coverage=coverage,
        claims=results,
        **quality,
    )


def analyze(payload, *, include_trace=True):
    """Compare snapshots. Callers that already build a graph may omit the trace index."""
    c = Case.model_validate(payload)
    before = assess(c, c.reviewed, original=True)
    citation_intervals = {} if include_trace else None
    now = assess(c, c.as_of, citation_intervals=citation_intervals)
    changes = [
        f"{a['id']} · {a['result']} → {b['result']}"
        for a, b in zip(before["claims"], now["claims"], strict=True)
        if a["result"] != b["result"]
    ]
    links = detection_context(c)
    context = sorted({r["outcome"] for r in links})
    review = trail(c, now)
    if any(review["holds"].values()):
        now["mode"] = "Review required"
    if include_trace:
        now["trace"] = evidence_trace(c, now, citation_intervals)
    return dict(
        tool=NAME,
        case_id=c.case_id,
        version=1,
        release=RELEASE,
        previous=before,
        changes=changes,
        handoff=links,
        review=review,
        received_later=[
            e.id
            for e in c.evidence
            if c.reviewed < e.received <= c.as_of and e.start < c.end and e.end > c.start
        ],
        detection_context=context,
        **now,
        metrics={
            "Claims": len(c.claims),
            "Supported": sum(x["result"] == "SUPPORTED" for x in now["claims"]),
            "Blockers": len(now["blockers"]),
            "Changed": len(changes),
        },
        reason="Exact counts over [start, end). Complete coverage is supplied by the reviewer. "
        "Detection results are context only. A human must approve any decision.",
    )
