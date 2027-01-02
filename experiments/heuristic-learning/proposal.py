"""Advisory next checks only. Never approves, escalates or mutates a case."""
from closurelens_review.core import analyze

def route(case, report):
    # Only call with a result freshly derived by analyze(case), as in recommend().
    gate=report["gates"]
    claims={x["result"] for x in report["claims"]}
    contradictions=[x for x in report["claims"] if x["result"]=="CONTRADICTED"]
    reasons=[]
    # Never imply activity was observed merely because an asserted count is contradicted.
    if not gate["OBSERVED"] or any(x["observed"] > 0 for x in contradictions):
        reasons.append("inspect_observed_activity")
    if any(report["review"]["holds"].values()) or not gate["COVERAGE"] or "INSUFFICIENT_EVIDENCE" in claims:
        reasons.append("collect_evidence")
    # Preserve a count discrepancy even when actual activity needs priority.
    if contradictions:
        reasons.append("reconcile_claim_count")
    if not gate["REQUIRED"]:
        reasons.append("complete_required_checks")
    if not gate["CITATIONS"] or "CITATION_GAP" in claims:
        reasons.append("repair_citations")
    if not gate["DRAFT"] or not gate["UNRESOLVED"]:
        reasons.append("resolve_draft_or_open_items")
    m=case.get("mail_context")
    if m and not m.get("proof") and (not m["complete"] or any(m[k] for k in ("confirmed","potential","unknown","unmatched"))):
        reasons.append("verify_external_context")
    if not reasons:
        reasons.append("human_review" if report["mode"]=="Ready for human review" else "manual_review_unknown_reason")
    return dict(primary=reasons[0],all_reasons=reasons,disposition=report["mode"],automatic_action=False)

def recommend(case):
    return route(case,analyze(case))
