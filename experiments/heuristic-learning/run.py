import sys,json
from pathlib import Path
from compare import compare,ROOT
from proposal import route
def main():
    split=sys.argv[1]
    rows=compare(split,route)
    exact=sum(r["proposal"]["primary"]==r["expected"] for r in rows)
    summary={"split":split,"families":len(rows),"exact_routing":exact,
             "score_false_ready":sum(r["score_only"]=="human_review" and r["expected"]!="human_review" for r in rows),
             "engine_false_ready":sum(r["existing_mode"]=="human_review" and r["expected"]!="human_review" for r in rows),
             "candidate_false_ready":sum(r["proposal"]["primary"]=="human_review" and r["expected"]!="human_review" for r in rows)}
    (ROOT/f"{split}-result.json").write_text(json.dumps({"summary":summary,"cases":rows},indent=2)+"\n",encoding="utf-8")
    print(summary)
    assert exact==len(rows), "do not promote: missed routing expectation"
    assert summary["candidate_false_ready"]==0
if __name__=="__main__":main()
