"""Explicit transfer of failed quality gates, without inferring an incident outcome."""

from pydantic import StrictBool
from formats import Strict, digest
from .scope import Key, Time
from .engine import Case, analyze

GATES = {"REQUIRED", "COVERAGE", "CLAIMS", "CITATIONS", "OBSERVED", "UNRESOLVED", "DRAFT"}


class Transfer(Strict):
    case: dict
    findings: dict
    shift: Key
    due: Time
    tenant_verified: StrictBool


def transfer(t):
    c = Case.model_validate(t.case)
    f = t.findings
    gates = f.get("gates")
    if (
        not t.tenant_verified
        or f.get("tool") != "ClosureLens"
        or f.get("case_id") != c.case_id
        or type(f.get("version")) is not int
        or f.get("version") != 1
    ):
        raise ValueError("Confirm tenant, case ID and ClosureLens version")
    if (
        not isinstance(gates, dict)
        or set(gates) != GATES
        or any(type(x) is not bool for x in gates.values())
    ):
        raise ValueError("Invalid gate set")
    if t.shift != c.shifts[-1].id or t.due < c.as_of:
        raise ValueError("Use the latest shift and a future deadline")
    keys = sorted(k for k, v in gates.items() if not v)
    fingerprint = digest(f)
    if not keys or any(x.origin_digest == fingerprint for x in c.commitments):
        raise ValueError("No new unmet gates")
    todos = [
        dict(
            id="CL-" + k + "-" + fingerprint[:8],
            opened=t.shift,
            kind="review",
            detail="ClosureLens / " + k,
            due=t.due.isoformat(),
            origin_digest=fingerprint,
        )
        for k in keys
    ]
    proposed = {**t.case, "commitments": t.case["commitments"] + todos}
    return dict(case=proposed, added=[x["id"] for x in todos], review=analyze(proposed))


def install(app, checked):
    @app.post("/from-closure")
    def handoff(data: Transfer):
        return checked(transfer, data)
