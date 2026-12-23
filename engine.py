"""Time-bounded review for a single scoped subject. No automatic closure."""

from typing import Literal
from collections import defaultdict
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from formats import PROFILES, project
from quality import Statement, Decision, Gap, audit, merge_gaps, trail, detection_context

NAME = "ClosureLens"
PORT = 8766
RELEASE = "2.0.0"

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


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Event(Strict):
    id: str = Field(min_length=1)
    time: AwareDatetime
    action: str = Field(min_length=1)


class Evidence(Strict):
    profile: str = "generic"
    import_hash: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")
    id: str = Field(min_length=1)
    source: str = Field(min_length=1)
    start: AwareDatetime
    end: AwareDatetime
    received: AwareDatetime
    status: Literal["complete", "partial", "failed", "truncated", "unavailable"]
    events: list[Event]

    @model_validator(mode="after")
    def validate_times(self):
        if self.profile not in PROFILES:
            raise ValueError("Unknown evidence profile")
        if not self.start < self.end <= self.received:
            raise ValueError("Evidence requires start < end <= received")
        if self.status in ("failed", "unavailable") and self.events:
            raise ValueError("Failed queries cannot supply events")
        if any(not self.start <= e.time < self.end for e in self.events):
            raise ValueError("Event outside evidence coverage")
        return self


class Claim(Strict):
    id: str = Field(min_length=1)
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
    case_id: str = Field(min_length=1)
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
    additional_checks: dict[str, str] = {}
    unresolved: list[str] = []
    detection: dict | None = None
    mail_context: MailContext | None = Field(default=None, exclude_if=lambda x: x is None)

    @model_validator(mode="after")
    def validate_case(self):
        if self.policy not in POLICIES or not self.subject.strip() or not self.case_id.strip():
            raise ValueError("Choose a known policy, case and subject")
        if sum(len(e.events) for e in self.evidence) > 20000 or len(self.additional_checks) > 50:
            raise ValueError("Limit to 20,000 events and 50 extra checks")
        if len(set(f.finding_id for f in self.confirmed_gaps)) != len(self.confirmed_gaps):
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


def assess(c, when, *, original=False):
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
        refs = [rec for rec in records if rec.id in claim.refs]
        cited = {
            event.id
            for rec in refs
            for event in rec.events
            if event.action == claim.action and c.start <= event.time < c.end
        }
        invalid = sorted(set(claim.refs) - {r.id for r in refs})
        if len(ids) > claim.count or (not coverage[claim.source] and len(ids) != claim.count):
            state = "CONTRADICTED"
        elif coverage[claim.source]:
            state = "INSUFFICIENT_EVIDENCE"
        elif invalid or gaps(c, refs) or set(ids) != cited:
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
                citations_ok=not (invalid or gaps(c, refs) or set(ids) != cited),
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


def analyze(payload):
    c = Case.model_validate(payload)
    before = assess(c, c.reviewed, original=True)
    now = assess(c, c.as_of)
    changes = [
        f"{a['id']} · {a['result']} → {b['result']}"
        for a, b in zip(before["claims"], now["claims"])
        if a["result"] != b["result"]
    ]
    links = detection_context(c)
    context = sorted({r["outcome"] for r in links})
    return dict(
        tool=NAME,
        case_id=c.case_id,
        version=1,
        release=RELEASE,
        previous=before,
        changes=changes,
        handoff=links,
        review=trail(c, now),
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


IMPORTS = {
    "evidence": {
        "fields": {"id": "str", "time": "clock", "action": "str"},
        "settings": {
            "id": "E3",
            "source": "authentication",
            "start": "2026-12-01T10:00:00Z",
            "end": "2026-12-01T10:05:00Z",
            "received": "2026-12-01T10:12:00Z",
            "status": "partial",
            "actions": {},
        },
    }
}


def apply_import(case, upload):
    events, audit = project(upload, IMPORTS)
    settings = dict(upload.settings)
    values = settings.pop("actions", {})
    if not isinstance(values, dict):
        raise ValueError("Use an explicit action map")
    for e in events:
        e["action"] = values.get(e["action"], e["action"])
    if audit["warnings"]:
        settings["status"] = "truncated"
    if set(settings) != {"id", "source", "start", "end", "received", "status"}:
        raise ValueError("Supply evidence ID, source, interval, receipt and query status")
    record = dict(settings, events=events, profile=upload.profile, import_hash=audit["file_sha256"])
    return {**case, "evidence": [*case["evidence"], record]}, audit
