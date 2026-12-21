"""Replay an incident across shifts. Silence never resolves work."""

from collections import Counter
from typing import Literal

from pydantic import Field, model_validator
from formats import Strict, replace_rows
from .scope import Key, Scope, Text, Time, distinct

NAME, PORT, RELEASE = "ShiftTrace", 8767, "1.0.0"
IMPORTS = {
    "evidence": {
        "fields": {"id": "str", "time": "clock", "received": "clock", "items": "list", "source": "str"},
        "limit": 4000,
    }
}
SEVERITY = ("low", "medium", "high", "critical")


class Commitment(Strict):
    id: Key
    opened: Key
    kind: Literal["action", "concern", "review"] = "action"
    detail: Text
    due: Time
    origin_digest: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")


class Proof(Strict):
    id: Key
    time: Time
    received: Time
    items: list[Key] = Field(max_length=120)
    source: Key


class Resolution(Strict):
    item: Key
    reason: Text
    refs: list[Key] = Field(max_length=100)


class Shift(Strict):
    id: Key
    time: Time
    owner: Key | None = None
    acknowledged_by: Key | None = None
    severity: Literal["low", "medium", "high", "critical"]
    state: Literal["investigating", "monitoring", "closing", "closed"]
    note: Text
    mentions: list[Key] = Field(max_length=120)
    refs: list[Key] = Field(max_length=500)
    resolutions: list[Resolution] = Field(default=[], max_length=120)
    reason: Text | None = None
    decision_refs: list[Key] = Field(default=[], max_length=100)


class Case(Scope):
    tenant: Key
    as_of: Time
    commitments: list[Commitment] = Field(max_length=120)
    evidence: list[Proof] = Field(max_length=4000)
    shifts: list[Shift] = Field(min_length=1, max_length=60)

    @model_validator(mode="after")
    def coherent(self):
        for group in [self.shifts, self.evidence, self.commitments]:
            distinct(x.id for x in group)
        shifts = {s.id: s.time for s in self.shifts}
        opened = {c.id: shifts.get(c.opened) for c in self.commitments}
        if any(opened[c.id] is None or c.due < opened[c.id] for c in self.commitments):
            raise ValueError("Check opening shift and due time")
        if self.shifts[-1].time > self.as_of or any(
            a.time >= b.time for a, b in zip(self.shifts, self.shifts[1:])
        ):
            raise ValueError("Use increasing shift times up to the cutoff")
        for p in self.evidence:
            distinct(p.items)
            if p.time > p.received or set(p.items) - opened.keys():
                raise ValueError("Check evidence receipt or linked commitments")
        for s in self.shifts:
            for row in (s.mentions, s.refs, s.decision_refs, [r.item for r in s.resolutions]):
                distinct(row)
            for r in s.resolutions:
                distinct(r.refs)
            if any(
                k not in opened or opened[k] > s.time for k in s.mentions + [r.item for r in s.resolutions]
            ):
                raise ValueError("Commitments must exist by the referenced shift")
        return self


def apply_import(case, upload):
    return replace_rows(case, upload, IMPORTS)


def analyze(payload):
    c = Case.model_validate(payload)
    evidence = {x.id: x for x in c.evidence}
    tasks = {x.id: x for x in c.commitments}
    rows = []
    unresolved = {}
    settled = {}
    owner = None
    transfers = 0
    prior_refs = set()
    required_level = 0
    prior_state = None
    flags = Counter()
    for s in c.shifts:
        fresh = [t.id for t in c.commitments if t.opened == s.id]
        for key in fresh:
            unresolved[key] = set()
        issues = []

        def flag(code, subject=None):
            issues.append(dict(code=code, subject=subject))
            flags[code] += 1

        usable = {k for k in s.refs if k in evidence and evidence[k].received <= s.time}
        for k in sorted(set(s.refs) - usable):
            flag("UNKNOWN_REF" if k not in evidence else "NOT_AVAILABLE", k)
        for k in usable:
            for item in evidence[k].items:
                if item in unresolved:
                    unresolved[item].add(k)
        if s.owner is None:
            flag("OWNER_GAP")
        else:
            if owner and owner.casefold() != s.owner.casefold():
                transfers += 1
            owner = s.owner
            if not s.acknowledged_by or s.owner.casefold() != s.acknowledged_by.casefold():
                flag("ACK_MISSING")
        resolved = []
        rejected = []
        for r in s.resolutions:
            if r.item not in unresolved:
                raise ValueError("A resolution is repeated. Use a new commitment for a reopened item.")
            if not r.refs or any(k not in usable or r.item not in evidence[k].items for k in r.refs):
                flag("UNPROVEN", r.item)
                rejected.append(r.item)
                continue
            resolved.append(r.item)
            settled[r.item] = s.id
            del unresolved[r.item]
        missing = sorted(set(unresolved) - set(s.mentions))
        for k in missing:
            flag("OMITTED", k)
        lost = sorted(set().union(*unresolved.values()) - usable)
        for k in lost:
            flag("REF_LOST", k)
        for k in sorted(set(s.mentions) & (set(settled) - set(resolved))):
            flag("STALE_ITEM", k)
        level = SEVERITY.index(s.severity)
        supported = bool(s.reason and s.decision_refs and set(s.decision_refs) <= usable)
        if level < required_level and not supported:
            flag("DOWNGRADE")
        else:
            required_level = level
        if prior_state == "investigating" and s.state == "monitoring" and not supported:
            flag("DECISION_DRIFT")
        if s.state in ("closed", "closing"):
            if unresolved:
                flag("OPEN_AT_CLOSE")
            if not supported:
                flag("NO_CLOSURE_BASIS")
        cutoff = c.as_of if s == c.shifts[-1] else s.time
        late = [k for k in unresolved if tasks[k].due < cutoff]
        for k in late:
            flag("OVERDUE", k)
        rows.append(
            dict(
                id=s.id,
                time=s.time.isoformat(),
                owner=s.owner,
                severity=s.severity,
                state=s.state,
                minimum_level=SEVERITY[required_level],
                opened=fresh,
                open=list(unresolved),
                resolved=resolved,
                rejected=rejected,
                omitted=missing,
                lost_refs=lost,
                dropped_since_last=sorted(prior_refs - usable),
                usable=sorted(usable),
                overdue=late,
                issues=issues,
                decision_supported=supported,
            )
        )
        prior_state = s.state
        prior_refs = usable
    last = rows[-1]
    open_items = sorted(unresolved, key=lambda k: (tasks[k].due, k))
    draft = dict(
        tool=NAME,
        version=1,
        case_id=c.case_id,
        tenant=c.tenant,
        as_of=c.as_of.isoformat(),
        shift=last["id"],
        owner_to_confirm=last["owner"],
        severity_to_review=last["minimum_level"],
        acknowledged=False,
        work=[
            dict(
                id=k,
                kind=tasks[k].kind,
                detail=tasks[k].detail,
                due=tasks[k].due.isoformat(),
                refs=sorted(unresolved[k]),
                overdue=k in last["overdue"],
            )
            for k in open_items
        ],
        verify=last["issues"],
    )
    return dict(
        tool=NAME,
        version=1,
        release=RELEASE,
        case_id=c.case_id,
        metrics={
            "Open": len(unresolved),
            "Missing now": len(last["omitted"]),
            "Overdue": len(last["overdue"]),
            "Transfers": transfers,
        },
        timeline=rows,
        flag_counts=dict(flags),
        open=open_items,
        settled=settled,
        draft=draft,
        hold=bool(last["issues"] or unresolved),
        as_of=c.as_of.isoformat(),
    )
