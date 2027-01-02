"""Frozen, synthetic scenario families, not adjusted from candidate results."""
from pathlib import Path
from copy import deepcopy
import json,hashlib

ROOT=Path(__file__).resolve().parent
START="2026-11-21T10:00:00Z"
END="2026-11-21T10:10:00Z"
RECEIVED="2026-11-21T10:11:00Z"
REVIEWED="2026-11-21T10:12:00Z"
ASOF="2026-11-21T10:15:00Z"
def base(name,policy="suspicious-login",checks=(("authentication","success"),("mfa","denied"))):
    return dict(case_id=name,subject="Synthetic subject",policy=policy,investigator="Lab analyst",
                start=START,end=END,reviewed=REVIEWED,as_of=ASOF,evidence=[
                   dict(id=f"E{i}",source=source,start=START,end=END,received=RECEIVED,status="complete",events=[])
                   for i,(source,_action) in enumerate(checks)],
                claims=[dict(id=f"C{i}",source=source,action=action,count=0,refs=[f"E{i}"])
                        for i,(source,action) in enumerate(checks)])

def event(c,i,at="2026-11-21T10:04:00Z"):
    c["evidence"][i]["events"].append(dict(id=f"OBS{i}",time=at,action=c["claims"][i]["action"]))
def change(name,kind,policy=None,checks=None):
    c=base(name,policy,checks) if policy else base(name)
    if kind=="ready": pass
    elif kind=="observed_supported":event(c,0);c["claims"][0]["count"]=1
    elif kind=="contradicted":event(c,0)
    elif kind=="partial":c["evidence"][1]["status"]="partial"
    elif kind=="missing_required":c["claims"].pop()
    elif kind=="citation":c["claims"][0]["refs"]=[]
    elif kind=="future":
        c["evidence"].append(dict(c["evidence"][0],id="E-later",received="2026-11-21T10:16:00Z"))
    elif kind=="draft":c["statements"]=[dict(claim_id="C0",count=1,origin="model")]
    elif kind=="unresolved":c["unresolved"]=["Review account owner confirmation"]
    elif kind=="mail":c["mail_context"]=dict(digest="a"*64,as_of=ASOF,confirmed=0,potential=1,unknown=0,unmatched=0,complete=True)
    elif kind=="mixed_observed_gap":event(c,0);c["claims"][0]["count"]=1;c["evidence"][1]["status"]="partial"
    elif kind=="late_contradiction":
        c["evidence"].append(dict(c["evidence"][0],id="E-later",received="2026-11-21T10:13:00Z",events=[
            dict(id="late-observed",time="2026-11-21T10:09:00Z",action=c["claims"][0]["action"])]))
    else:raise ValueError(kind)
    return c

# The primary action labels are specified from the scenario facts, not from a report.
DEV=[
 ("dev-ready","ready","human_review"),
 ("dev-observed","observed_supported","inspect_observed_activity"),
 ("dev-partial","partial","collect_evidence"),
 ("dev-citation","citation","repair_citations"),
 ("dev-draft","draft","resolve_draft_or_open_items"),
 ("dev-future","future","collect_evidence"),
]
HOLD=[
 ("h-ready-login","ready","human_review","suspicious-login",(("authentication","success"),("mfa","denied"))),
 ("h-ready-phish","ready","human_review","phishing",(("mail","delivered"),("web","clicked"))),
 ("h-observed","observed_supported","inspect_observed_activity","endpoint-alert",(("endpoint","executed"),("network","connected"))),
 ("h-contradiction","contradicted","inspect_observed_activity","brute-force",(("authentication","success"),("lockout","locked"))),
 ("h-incomplete","partial","collect_evidence","token-abuse",(("oauth","granted"),("authentication","success"))),
 ("h-future","future","collect_evidence","remote-access",(("vpn","connected"),("authentication","success"))),
 ("h-missing-check","missing_required","complete_required_checks","inbox-rule",(("mailbox","forward"),("mail","forwarded"))),
 ("h-citation","citation","repair_citations","privilege-change",(("directory","granted"),("authentication","success"))),
 ("h-draft","draft","resolve_draft_or_open_items","cloud-change",(("cloud","modified"),("directory","granted"))),
 ("h-unresolved","unresolved","resolve_draft_or_open_items","mfa-fatigue",(("mfa","approved"),("authentication","success"))),
 ("h-mail-proof","mail","verify_external_context","phishing",(("mail","delivered"),("web","clicked"))),
 ("h-mixed","mixed_observed_gap","inspect_observed_activity","data-transfer",(("storage","downloaded"),("network","uploaded"))),
 ("h-late","late_contradiction","inspect_observed_activity","malicious-link",(("web","clicked"),("endpoint","executed"))),
 ("h-ready-network","ready","human_review","data-transfer",(("storage","downloaded"),("network","uploaded"))),
 ("h-failed-context","partial","collect_evidence","cloud-change",(("cloud","modified"),("directory","granted"))),
 ("h-repair-refs","citation","repair_citations","remote-access",(("vpn","connected"),("authentication","success"))),
]
def main():
    receipts={}
    for split,scenarios in (("development",DEV),("holdout",HOLD)):
        rows=[]
        for name,kind,label,*opts in scenarios:
            c=change(name,kind,*opts)
            if name=="h-failed-context": c["evidence"][1]["status"]="failed"
            rows.append(dict(id=name,expected=label,case=c))
        b=(json.dumps(rows,indent=2)+"\n").encode()
        p=ROOT/f"{split}.json"
        if p.exists() and p.read_bytes()!=b:raise ValueError("Frozen fixture differs")
        p.write_bytes(b)
        receipts[split]={"sha256":hashlib.sha256(b).hexdigest(),"families":len(rows)}
    (ROOT/"fixture-receipts.json").write_text(json.dumps(receipts,indent=2)+"\n",encoding="utf-8")
if __name__=="__main__":main()
