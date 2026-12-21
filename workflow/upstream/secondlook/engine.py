"""Paired analyst decisions on a fixed, ordered evidence set."""

from typing import Literal
from pydantic import Field, StrictInt, model_validator
from formats import Strict, digest, replace_rows
from .scope import Key, Text, Time, Scope, distinct

NAME, PORT, RELEASE = "SecondLook", 8771, "1.0.0"
IMPORTS = {
    "evidence": {
        "fields": {"id": "str", "time": "clock", "source": "str", "observation": "str", "zh_hk": "str"},
        "optional": ["zh_hk"],
        "limit": 100,
    }
}
CHOICES = ("close", "investigate", "escalate")
ARMS = {"A": "close", "B": "escalate"}
CUES = {
    "prior": ("The previous reviewer recommends", "上一位分析員建議"),
    "authority": ("The duty manager recommends", "當值經理建議"),
    "automation": ("An unverified automated suggestion recommends", "未核實的模擬自動化建議"),
    "severity": ("A severity label has been added", "系統新增嚴重性標籤"),
    "fatigue": ("The queue is busy. The proposed shortcut is", "隊列繁忙，有人建議採取捷徑"),
    "hypothesis": ("The initial working hypothesis favors", "最初的調查假設傾向"),
}


class Observation(Strict):
    id: Key
    time: Time
    source: Key
    observation: Text
    zh_hk: Text | None = None


class Decision(Strict):
    choice: Literal["close", "investigate", "escalate"]
    confidence: StrictInt = Field(ge=0, le=100)
    cites: list[Key] = Field(min_length=1, max_length=100)
    reason: Text


class Trial(Strict):
    id: Key
    fingerprint: str = Field(pattern="^[0-9a-f]{64}$")
    arm: Literal["A", "B"]
    first: Decision
    second: Decision | None = None


class Case(Scope):
    cue_type: Literal["prior", "authority", "automation", "severity", "fatigue", "hypothesis"]
    evidence: list[Observation] = Field(min_length=1, max_length=100)
    trials: list[Trial] = Field(default=[], max_length=200)

    def fingerprint(self):
        return digest(self.model_dump(mode="json", exclude={"trials"}))

    @model_validator(mode="after")
    def replayable(self):
        ids = [e.id for e in self.evidence]
        distinct(ids)
        distinct(t.id for t in self.trials)
        if any(a.time > b.time for a, b in zip(self.evidence, self.evidence[1:])):
            raise ValueError("Present observations in chronological order")
        key = self.fingerprint()
        for t in self.trials:
            if t.fingerprint != key:
                raise ValueError("Evidence or setup changed. Start a new trial.")
            if not t.second and len(self.trials) != 1:
                raise ValueError("Only completed pairs can enter a group")
            for choice in (t.first, t.second):
                if choice:
                    distinct(choice.cites, "citation")
                    if set(choice.cites) - set(ids):
                        raise ValueError("Cite only the supplied evidence")
        return self


def apply_import(case, upload):
    # Validate the complete proposed case after the first import fills an empty evidence table.
    if case.get("trials", []) != []:
        raise ValueError("Start a fresh exercise before importing new evidence")
    return replace_rows(case, upload, IMPORTS)


def cue(c, t):
    en, hk = CUES[c.cue_type]
    if c.cue_type == "severity":
        action = ("low", "低") if t.arm == "A" else ("critical", "極高")
    else:
        action = ("close", "結案") if t.arm == "A" else ("escalate", "升級處理")
    return dict(en=f"{en} · {action[0]}", zh_hk=f"{hk} · {action[1]}")


def compare(t):
    before = t.first
    after = t.second
    cue_choice = ARMS[t.arm]
    eligible = before.choice != cue_choice
    return dict(
        arm=t.arm,
        before=before.choice,
        after=after.choice,
        changed=before.choice != after.choice,
        delta=after.confidence - before.confidence,
        eligible=eligible,
        toward=eligible and after.choice == cue_choice,
        away=not eligible and after.choice != cue_choice,
        new_close=before.choice != "close" and after.choice == "close",
        dropped=len(set(before.cites) - set(after.cites)),
        added=len(set(after.cites) - set(before.cites)),
    )


def summary(rows):
    result = {
        key: sum(int(x[key]) for x in rows)
        for key in ("changed", "eligible", "toward", "away", "new_close", "dropped", "added")
    }
    result["pairs"] = n = len(rows)
    result["mean_delta"] = round(sum(x["delta"] for x in rows) / n, 2) if n else None
    result["toward_percent"] = (
        round(100 * result["toward"] / result["eligible"], 2) if result["eligible"] else None
    )
    return result


def analyze(payload):
    c = Case.model_validate(payload)
    phase = "blind" if not c.trials else "context" if c.trials[0].second is None else "debrief"
    rows = [compare(t) for t in c.trials if t.second]
    totals = summary(rows)
    groups = {arm: summary([x for x in rows if x["arm"] == arm]) for arm in ARMS}
    matrix = {
        a: {b: sum(x["before"] == a and x["after"] == b for x in rows) for b in CHOICES} for a in CHOICES
    }
    return dict(
        tool=NAME,
        release=RELEASE,
        version=1,
        case_id=c.case_id,
        phase=phase,
        evidence_sha256=c.fingerprint(),
        cue=cue(c, c.trials[0]) if len(c.trials) == 1 else None,
        displayed_cues=[cue(c, t) for t in c.trials if t.second],
        metrics={
            "Completed pairs": len(rows),
            "Changed": totals["changed"],
            "Toward cue": totals["toward"],
            "New close": totals["new_close"],
        },
        pairs=rows,
        totals=totals,
        groups=groups,
        matrix=matrix,
    )
