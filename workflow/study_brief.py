"""Only fixed vocabulary, numeric summaries and normalized times enter masked reports."""

from formats import PROFILES


def analysis_pages(studies, tr, clock):
    def title(tool, en, hk):
        return tool + " / " + tr(en, hk)

    def names(*pairs):
        return [tr(*p) for p in pairs]

    evidence = []
    plans = []
    if "ExposureLedger" in studies:
        s = studies["ExposureLedger"]
        c = s["counts"]
        evidence.append(
            (
                title("ExposureLedger", "External delivery evidence", "外部送達證據"),
                names(
                    ("Received", "收件"),
                    ("Confirmed", "確認送達"),
                    ("Potential", "可能"),
                    ("Blocked", "已阻止"),
                    ("Unknown", "未明"),
                    ("Local", "內部處理"),
                    ("No match", "未命中"),
                ),
                [
                    [
                        s["received"],
                        c["confirmed"],
                        c["potential"],
                        c["blocked"],
                        c["unknown"],
                        c["local"],
                        c["outside"],
                    ]
                ],
            )
        )
        evidence.append(
            (
                tr("Transport records and independent review evidence", "傳送紀錄與獨立覆核證據"),
                names(
                    ("Rule history", "規則歷史"),
                    ("Orphan traces", "未配對追蹤"),
                    ("Traces linked to receipts", "與覆核證據配對的追蹤"),
                    ("Follow-up", "跟進"),
                ),
                [
                    [
                        tr("Complete", "完整") if s["complete"] else tr("Partial", "局部"),
                        s["unmatched"],
                        s["corroborated"],
                        tr("Proof required", "需提交證明")
                        if s["attention"]
                        else tr("No hold", "沒有暫緩要求"),
                    ]
                ],
            )
        )
    if "BlockImpact" in studies:
        s = studies["BlockImpact"]
        evidence.append(
            (
                title("BlockImpact", "Historical traffic only", "只計歷史流量"),
                names(
                    ("Allowed", "獲准"),
                    ("Denied", "拒絕"),
                    ("Critical endpoints", "關鍵端點"),
                    ("Exceptions", "例外"),
                    ("Same-domain deliveries", "同網域送達"),
                ),
                [
                    [
                        s["allowed"],
                        s["denied"],
                        s["critical_assets"],
                        s["exceptions"],
                        s["domain_deliveries"],
                    ]
                ],
            )
        )
    states = {
        "open": ("Open", "未完成"),
        "available": ("No task", "未建工作"),
        "resolved": ("Resolved", "已處理"),
        "training": ("Practice only", "只供演練"),
    }
    evidence.append(
        (
            tr("Linked analyses and ShiftTrace work", "已連結分析及 ShiftTrace 工作"),
            names(
                ("Analysis", "分析"),
                ("Profile", "格式"),
                ("Reference time", "參照時間"),
                ("Work", "交更工作"),
                ("Update", "更新"),
            ),
            [
                [
                    name,
                    " / ".join(PROFILES[profile][0] for profile in s["profiles"]),
                    clock(s["at"]),
                    tr(*states[s["work"]]),
                    tr("Rebuild", "需重建") if s["stale"] else "—",
                ]
                for name, s in studies.items()
            ],
        )
    )
    if "SightImpact" in studies:
        s = studies["SightImpact"]
        plans.append(
            (
                title("SightImpact", "Modeled coverage and monthly cost", "模擬覆蓋及每月成本"),
                names(
                    ("Plan", "方案"),
                    ("HKD / month", "港元／月"),
                    ("Covered pairs", "已覆蓋配對"),
                    ("Lost", "失去"),
                    ("Critical lost", "關鍵損失"),
                ),
                [
                    [label, f"{s[k]['cost'] / 100:,.2f}", s[k]["coverage"], s[k]["lost"], s[k]["critical"]]
                    for k, label in (
                        ("baseline", tr("Baseline", "原設定")),
                        ("scenario", tr("Proposed", "建議方案")),
                        ("alternative", tr("Alternative", "替代方案")),
                    )
                ],
            )
        )
        plans.append(
            (
                tr("Exact rule IDs shared with MissedSignal", "與 MissedSignal 完全相符的規則編號"),
                names(
                    ("Shared rules", "共同規則"),
                    ("Shared rules with a gap", "有缺口的共同規則"),
                    ("Feasible plans", "可行方案"),
                    ("Tested plans", "測試方案"),
                ),
                [[len(s["links"]), s["linked_gaps"], s["search"]["feasible"], s["search"]["combinations"]]],
            )
        )
    if "QueueTwin" in studies:
        s = studies["QueueTwin"]
        plans.append(
            (
                title("QueueTwin", "Simulated SLA outcomes", "模擬服務時限結果")
                + (
                    tr(" · recorded alert counts", " · 以已記錄警報數目試算")
                    if s["origin"] == "runs"
                    else tr(" · supplied scenario", " · 匯入情境")
                ),
                names(
                    ("Plan", "方案"),
                    ("Arrivals", "到達"),
                    ("Completed", "完成"),
                    ("Breaches", "逾時"),
                    ("Known outcomes", "已知結果"),
                    ("Backlog", "積壓"),
                ),
                [
                    [
                        label,
                        s[k]["arrivals"],
                        s[k]["completed"],
                        s[k]["breached"],
                        s[k]["decided"],
                        s[k]["backlog"],
                    ]
                    for k, label in (
                        ("baseline", tr("Baseline", "原設定")),
                        ("scenario", tr("Proposed", "建議方案")),
                    )
                ],
            )
        )
    if "SecondLook" in studies:
        s = studies["SecondLook"]["totals"]
        plans.append(
            (
                title("SecondLook", "Practice only, excluded from closure", "只供演練，不計入結案"),
                names(
                    ("Pairs", "配對"),
                    ("Changed", "改變決定"),
                    ("Toward cue", "轉向提示"),
                    ("Eligible", "適用分母"),
                    ("New close", "轉為結案"),
                ),
                [[s["pairs"], s["changed"], s["toward"], s["eligible"], s["new_close"]]],
            )
        )
    return [page for page in (evidence, plans) if page]


def overview(studies, tr, checks, pending):
    total = len(studies)
    s = studies.get("ExposureLedger")
    stale = sum(row["stale"] for row in studies.values())
    sentence = tr(
        f" The case includes {total} linked " + ("analysis." if total == 1 else "analyses."),
        f"已連結 {total} 項分析。",
    )
    if pending:
        sentence += tr(
            " One analysis task remains open."
            if pending == 1
            else f" {pending} analysis tasks remain open.",
            f"仍有 {pending} 項專項工作未完成。",
        )
    if s:
        n = s["counts"]["confirmed"]
        sentence += tr(
            " Transport records confirm one external delivery."
            if n == 1
            else f" Transport records confirm {n} external deliveries.",
            f"傳送紀錄確認有 {n} 封郵件送達外部。",
        )
    if s and s["attention"]:
        checks["mail"] = tr(
            "Reconcile transport traces and record proof in ShiftTrace before approval.",
            "批准前核對郵件追蹤，並在 ShiftTrace 記錄跟進證明。",
        )
    if stale:
        checks["refresh"] = tr(
            "Rebuild analyses that refer to earlier inputs.", "按最新輸入重建已失效的分析。"
        )
    return sentence
