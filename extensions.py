"""Manual review and bounded, de-identified team checks."""

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
import json
from pydantic import Field

from engine import POLICIES, VOCABULARY, analyze
from formats import Strict


class Move(Strict):
    action: Literal["return", "escalate", "approve"]
    reviewer: str
    reason: str
    fingerprint: str
    head: str


def decide(case, move):
    previous = analyze(case, include_trace=False)["review"]
    if (move.head, move.fingerprint) != (previous["head"], previous["fingerprint"]):
        raise ValueError("Review changed. Reassess first.")
    item = dict(
        action=move.action,
        reviewer=move.reviewer.strip(),
        reason=move.reason.strip(),
        at=datetime.now(timezone.utc).isoformat(),
        previous=move.head,
        fingerprint=move.fingerprint,
    )
    candidate = {**case, "decisions": [*case.get("decisions", []), item]}
    result = analyze(candidate, include_trace=False)
    return dict(case=candidate, state=result["review"]["state"])


class Batch(Strict):
    cases: list[dict] = Field(min_length=1, max_length=100)


def team(payload):
    flags = Counter()
    states = Counter()
    seen = set()
    rows = []
    for i, c in enumerate(payload.cases, 1):
        r = analyze(c, include_trace=False)
        case_id = r["case_id"].strip()
        if case_id in seen:
            raise ValueError("Choose one version per case")
        seen.add(case_id)
        state = r["review"]["state"]
        states[state] += 1
        issues = [k for k, v in r["gates"].items() if not v]
        held = any(r["review"]["holds"].values())
        flags.update(issues)
        rows.append(
            dict(
                number=i,
                state=state,
                ambiguous=sum(len(x["ambiguous_events"]) for x in r["handoff"]),
                quality=r["quality"],
                failures=issues,
                changed=len(r["changes"]),
                held=held,
                blocked=bool(r["blockers"]) or held,
            )
        )
    return dict(
        total=len(rows),
        decisions={k: states[k] for k in ("pending", "approve", "return", "escalate", "stale")},
        ambiguous=sum(bool(row["ambiguous"]) for row in rows),
        blocked=sum(x["blocked"] for x in rows),
        held=sum(x["held"] for x in rows),
        changed=sum(bool(x["changed"]) for x in rows),
        gaps=flags.most_common(),
        rows=rows,
    )


def install(app, checked):
    @app.get("/handoff/sample")
    def sample():
        return json.loads(
            Path(__file__).with_name("handoffs").joinpath("LAB-001.json").read_text(encoding="utf8")
        )

    @app.get("/policies")
    def policies():
        return dict(policies=POLICIES, actions={k: sorted(v) for k, v in VOCABULARY.items()})

    @app.post("/decision")
    def decision(case: dict, move: Move):
        return checked(decide, case, move)

    @app.post("/team")
    def aggregate(batch: Batch):
        return checked(team, batch)
