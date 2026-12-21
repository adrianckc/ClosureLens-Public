"""Stateless, two-step training flow. The reviewer's machine owns its case file."""

import secrets
from pydantic import Field
from formats import Strict, digest
from .engine import Case, Decision, analyze


class Response(Strict):
    case: dict
    snapshot: str
    response: Decision


class Batch(Strict):
    cases: list[dict] = Field(min_length=2, max_length=200)


def respond(req):
    c = Case.model_validate(req.case)
    if digest(req.case) != req.snapshot:
        raise ValueError("Reload the current evidence before submitting")
    decision = req.response.model_dump()
    if not c.trials:
        trial = dict(
            id=secrets.token_hex(12),
            fingerprint=c.fingerprint(),
            arm=secrets.choice(("A", "B")),
            first=decision,
        )
    elif len(c.trials) == 1 and c.trials[0].second is None:
        trial = {**c.trials[0].model_dump(), "second": decision}
    else:
        raise ValueError("This trial has already ended")
    case = {**req.case, "trials": [trial]}
    return {"case": case, "review": analyze(case)}


def cohort(batch):
    merged = []
    key = None
    for raw in batch.cases:
        c = Case.model_validate(raw)
        if key is not None and c.fingerprint() != key:
            raise ValueError("Compare identical evidence, order, profile and cue family only")
        if not c.trials or not all(t.second for t in c.trials):
            raise ValueError("Every file must contain complete pairs")
        key = c.fingerprint()
        merged.extend(x.model_dump() for x in c.trials)
    case = {**batch.cases[0], "trials": merged}
    return {"case": case, "review": analyze(case)}


def install(app, checked):
    @app.post("/respond")
    def record(req: Response):
        return checked(respond, req)

    @app.post("/cohort")
    def compare(batch: Batch):
        return checked(cohort, batch)
