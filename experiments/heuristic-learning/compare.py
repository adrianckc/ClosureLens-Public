"""Read-only experiment harness — the existing engine's result is the authority."""
import hashlib,json,sys
from pathlib import Path
from copy import deepcopy
from collections import Counter
from time import perf_counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]))
from closurelens_review.core import analyze
from closurelens_review.quality import digest

def load(split):
    p=ROOT/f"{split}.json"
    expected=json.loads((ROOT/"fixture-receipts.json").read_text(encoding="utf-8-sig"))[split]["sha256"]
    assert hashlib.sha256(p.read_bytes()).hexdigest()==expected
    return json.loads(p.read_text(encoding="utf-8"))

def compare(split, candidate=None):
    rows=[]
    for row in load(split):
        c=deepcopy(row["case"])
        before=digest(c)
        start=perf_counter()
        report=analyze(c)
        elapsed=perf_counter()-start
        assert before==digest(c)
        ready=report["mode"]=="Ready for human review"
        result={"id":row["id"],"expected":row["expected"],"existing_mode":"human_review" if ready else "review_required",
                "score_only":"human_review" if report["quality"]>=90 else "review_required",
                "quality":report["quality"],"gates":report["gates"],"holds":report["review"]["holds"],
                "claim_outcomes":[r["result"] for r in report["claims"]],"engine_ms":round(elapsed*1000,3)}
        if candidate:
            result["proposal"]=candidate(c,report)
            assert before==digest(c)
            assert result["proposal"]["disposition"]==report["mode"]
            assert not result["proposal"]["automatic_action"]
        rows.append(result)
    print("existing false-ready",sum(r["existing_mode"]=="human_review" and r["expected"]!="human_review" for r in rows))
    print("score-only false-ready",sum(r["score_only"]=="human_review" and r["expected"]!="human_review" for r in rows))
    for r in rows: print(r["id"],r["quality"],r["existing_mode"],r["claim_outcomes"],r.get("proposal"))
    if candidate:print("primary routing exact",sum(r["proposal"]["primary"]==r["expected"] for r in rows),"/",len(rows))
    return rows
if __name__=="__main__":
    split=sys.argv[1]
    compare(split)
