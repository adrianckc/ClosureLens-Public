"""Only fixed labels, sequence numbers, times and aggregate values enter the masked report."""


def describe(c, r, tr, stamp):
    gates = {
        "REQUIRED": tr(
            "Add the missing mandatory checks for the selected policy.", "補齊所選調查程序的必要檢查。"
        ),
        "COVERAGE": tr(
            "Obtain complete exports for the uncovered intervals. Confirm search scope and pagination.",
            "補回缺口時段的完整紀錄，核實查詢範圍與分頁。",
        ),
        "CLAIMS": tr(
            "Reconcile unsupported counts with the evidence available at the review cutoff.",
            "按覆核截點可用的證據，重新核對未獲支持的數量。",
        ),
        "CITATIONS": tr(
            "Correct references and cite every matching event and complete interval.",
            "修正引用，涵蓋所有相關事件及完整時段。",
        ),
        "OBSERVED": tr(
            "Investigate the observed policy indicators before accepting any disposition.",
            "確認已觀察到的必要調查指標，再決定處理方式。",
        ),
        "UNRESOLVED": tr(
            "Assign an owner to unresolved follow-ups and record the outcome.",
            "為尚未處理的事項指派負責人並記錄結果。",
        ),
        "DRAFT": tr(
            "Correct unlinked, inconsistent or unsupported draft statements.",
            "修訂未連結、數量不符或缺乏支持的草稿陳述。",
        ),
    }
    checks = {k: v for k, v in gates.items() if not r["gates"][k]}
    held = any(r["review"]["holds"].values())
    if held:
        checks["CUTOFF"] = tr(
            "Advance the cutoff and review the pending receipts or gap confirmations before approval.",
            "請推進覆核截點，核對尚未納入的證據或缺口確認紀錄，才考慮批准。",
        )
    if r["handoff"]:
        checks["DETECTION"] = tr(
            "Validate the MissedSignal handoff independently. A late match alone cannot establish a telemetry gap.",
            "獨立核實 MissedSignal 交接資料。延遲命中本身未能證明日誌有缺口。",
        )
    if any(x["ambiguous_events"] for x in r["handoff"]):
        checks["COLLISION"] = tr(
            "Resolve cross-source event ID collisions before using detection references.",
            "請先核實跨來源重複的事件編號，才採用偵測引用。",
        )
    if r["review"]["state"] == "stale":
        checks["REVIEW"] = tr(
            "The prior decision covers a different snapshot. Request a fresh review.",
            "舊決定只適用於先前快照，請重新覆核。",
        )
    if not checks:
        checks["REVIEW"] = tr(
            "Confirm the scope and obtain independent human review.", "核對範圍並安排獨立人工覆核。"
        )
    states = {
        "SUPPORTED": tr("Supported", "有證據支持"),
        "CONTRADICTED": tr("Contradicted", "證據矛盾"),
        "INSUFFICIENT_EVIDENCE": tr("Incomplete", "證據不足"),
        "CITATION_GAP": tr("Citation gap", "引用不足"),
        "COUNT_MISMATCH": tr("Count mismatch", "數量不符"),
        "UNLINKED": tr("Unlinked", "未連結"),
    }
    status = {
        "pending": tr("Pending", "待覆核"),
        "return": tr("Returned", "已退回"),
        "escalate": tr("Escalated", "已升級"),
        "approve": tr("Reviewed", "已覆核"),
        "stale": tr("Recheck", "須再審"),
    }
    names = {k: f"S{i}" for i, k in enumerate(r["coverage"], 1)}
    scoped = [
        (
            f"C{i}",
            names[x["source"]],
            x["expected"],
            x["observed"],
            states[y["result"]],
            states[x["result"]],
        )
        for i, (x, y) in enumerate(zip(r["claims"], r["previous"]["claims"], strict=True), 1)
    ]
    trace = r["trace"]
    receipts = trace["receipts"]
    tables = [
        (
            tr("Observed evidence at the cutoff", "覆核截點的紀錄事實"),
            tr(
                ["Receipts", "After review", "Distinct events", "Duplicate rows", "Failed or unavailable"],
                ["證據份數", "初審後收到", "不同事件", "重複行數", "失敗或無法取得"],
            ),
            [(
                len(receipts), sum(item["late"] for item in receipts), len(trace["facts"]),
                trace["duplicate_rows"], sum(item["status"] in ("failed", "unavailable") for item in receipts),
            )],
        ),
        (
            tr("Evidence ledger", "陳述核對"),
            tr(
                ["Claim", "Source", "Stated", "Seen", "Original", "Current"],
                ["陳述", "來源", "聲稱", "觀察", "初審", "現況"],
            ),
            scoped,
        ),
        (
            tr("Source coverage", "來源覆蓋"),
            tr(
                ["Source", "Coverage", "In scope", "Gaps", "Confirmed gaps"],
                ["來源", "覆蓋", "範圍內證據", "缺口", "已核實缺口"],
            ),
            [
                (
                    names[x["source"]],
                    f"{x['coverage_pct']}%",
                    len(x["evidence"]),
                    len(x["gaps"]),
                    len(x["confirmed"]),
                )
                for x in r["sources"]
            ],
        ),
        (
            tr("Missing intervals", "缺失時段"),
            tr(["Source", "Start", "End"], ["來源", "開始", "結束"]),
            [(names[k], stamp(a), stamp(b)) for k, v in r["coverage"].items() for a, b in v],
        ),
    ]
    if r["statements"]:
        tables.append(
            (
                tr("Draft checks", "草稿檢查"),
                tr(["No.", "Origin", "Stated", "Result"], ["編號", "來源", "聲稱", "結果"]),
                [
                    (
                        i,
                        "AI" if s["origin"] == "model" else tr("Analyst", "分析員"),
                        s["count"],
                        states[s["result"]],
                    )
                    for i, s in enumerate(r["statements"], 1)
                ],
            )
        )
    if r["handoff"]:
        links = r["handoff"]
        tables.append(
            (
                tr("MissedSignal context", "MissedSignal 關聯資料"),
                tr(
                    ["Runs", "Late ID and time links", "Incomplete or unknown"],
                    ["執行次數", "延遲事件編號及時間吻合", "未完整或未知"],
                ),
                [
                    (
                        len(links),
                        sum(len(x["late_matches"]) for x in links),
                        sum(not x["complete"] for x in links),
                    )
                ],
            )
        )
    before = stamp(c["reviewed"])
    after = stamp(c["as_of"])
    changed = len(r["changes"])
    return dict(
        title=tr("Investigation closure review", "調查結案覆核"),
        status=(
            tr("Return for investigation", "須進一步調查")
            if r["blockers"] or held
            else tr("Ready for human review", "可交人工覆核")
        )
        + " · "
        + status[r["review"]["state"]],
        summary=tr(
            f"From {before} to {after}, the review found {changed} changed claim verdict{'s' if changed != 1 else ''}. Completeness moved from {r['previous']['quality']} to {r['quality']} out of 100.",
            f"由 {before} 至 {after}，共有 {changed} 項陳述的判斷出現變化。完整度評分由 {r['previous']['quality']} 變為 {r['quality']} 分，滿分為 100。",
        ),
        metrics=list(
            zip(
                tr(
                    ["Claims", "Supported", "Blockers", "Changes"],
                    ["陳述", "有證據支持", "阻礙事項", "變動"],
                ),
                r["metrics"].values(),
                strict=True,
            )
        ),
        checks=checks,
        tables=tables,
        limit=tr(
            "Counts rely on declared coverage. Copies may share one origin. A score cannot authorize closure.",
            "統計依賴所申報的覆蓋範圍。多份紀錄可能來自同一來源。評分不能代替人工結案決定。",
        ) + (" " + checks["CUTOFF"] if held else ""),
    )


def team_brief(r, language):
    def tr(en, hk):
        return hk if language == "zh-HK" else en

    gates = tr(
        {
            "REQUIRED": "Mandatory checks",
            "COVERAGE": "Source coverage",
            "CLAIMS": "Claim support",
            "CITATIONS": "Citation integrity",
            "OBSERVED": "Observed indicators",
            "UNRESOLVED": "Open follow-ups",
            "DRAFT": "Draft consistency",
        },
        {
            "REQUIRED": "必要檢查",
            "COVERAGE": "來源覆蓋",
            "CLAIMS": "陳述依據",
            "CITATIONS": "引用完整性",
            "OBSERVED": "觀察到的指標",
            "UNRESOLVED": "跟進事項",
            "DRAFT": "草稿一致性",
        },
    )
    states = tr(
        {
            "approve": "Approved",
            "pending": "Pending",
            "return": "Returned",
            "escalate": "Escalated",
            "stale": "Stale",
        },
        {
            "approve": "已批准",
            "pending": "待覆核",
            "return": "退回",
            "escalate": "已升級",
            "stale": "待重審",
        },
    )
    n = r["total"]
    top = gates[r["gaps"][0][0]] if r["gaps"] else None
    stale = r["decisions"]["stale"]
    return dict(
        title=tr("Team investigation quality", "團隊調查質量覆核"),
        status=tr(f"Most frequent gap · {top}", f"最常見缺口 · {top}")
        if top
        else tr("No failed checks in this batch", "本批次全部檢查通過"),
        summary=tr(
            f"Of {n} distinct case{'s' if n != 1 else ''}, {r['blocked']} "
            f"{'has' if r['blocked'] == 1 else 'have'} blockers and {r['changed']} "
            f"{'has' if r['changed'] == 1 else 'have'} a changed claim verdict. "
            f"{r['ambiguous']} {'contains' if r['ambiguous'] == 1 else 'contain'} ambiguous detection references. "
            "A case may fail several checks.",
            f"共 {n} 宗不同案件，{r['blocked']} 宗未通過覆核，{r['changed']} 宗陳述判斷有變，{r['ambiguous']} 宗偵測引用有歧義。同一案件可有多項未通過檢查。",
        ),
        metrics=list(
            zip(
                tr(
                    ["Cases", "Blocked", "Changed", "Stale reviews"],
                    ["案件", "未通過", "判斷有變", "待重審"],
                ),
                [n, r["blocked"], r["changed"], stale],
                strict=True,
            )
        ),
        checks={
            "GAPS": tr(
                "Sample the most frequent failed checks and verify them against the original sources.",
                "抽查最常見的未通過項目，逐一核實原始來源。",
            )
            if top
            else tr("Recheck a sample against the original sources.", "抽查原始來源。"),
            "DECISIONS": tr(
                "Revisit stale decisions and assign an independent reviewer for pending cases.",
                "重審已過時的決定，為待覆核案件指派獨立覆核人。",
            ),
            "LEARNING": tr(
                "Use a recurring gap to design one team exercise and repeat the review.",
                "選擇一個重複缺口設計團隊演練，之後再覆核。",
            ),
        },
        limit=tr(
            "Each row is one supplied case. Missing cases and repeated staff are unknown. Do not use these results to rank analysts.",
            "每行代表一宗已提供的案件。未知有否缺漏及重複人員，請勿用作個人排名。",
        ) + (tr(
            f" Advance the cutoff for cases with pending evidence ({r['held']}).",
            f" 請為 {r['held']} 宗尚有證據待核對的個案推進覆核截點。",
        ) if r["held"] else ""),
        tables=[
            (
                tr("Unmet gates", "未通過的檢查"),
                tr(["Gate", "Cases", "Share"], ["檢查", "案件", "佔比"]),
                [(gates[k], count, f"{100 * count / n:.1f}%") for k, count in r["gaps"]],
            ),
            (
                tr("Case review queue", "待覆核清單"),
                tr(
                    ["Case", "Score", "Failed gates", "Changed claims", "Decision"],
                    ["案件", "評分", "未通過檢查", "陳述變動", "決定"],
                ),
                [
                    (
                        "C" + str(row["number"]),
                        row["quality"],
                        len(row["failures"]),
                        row["changed"],
                        tr("Awaiting cutoff", "待推進截點") if row["held"] else states[row["state"]],
                    )
                    for row in r["rows"]
                ],
            ),
        ],
    )
