"""Masked decision brief. Only engine enums, counts and normalized times reach the report."""

from datetime import timedelta, timezone
from formats import PROFILES
from .core import stamp
from .study_brief import analysis_pages, overview

STATUS = {
    "mail": ("Verify mailbox findings", "核實郵件分析"),
    "evidence": ("Reconcile evidence", "需要核對證據"),
    "assigned": ("Review work assigned", "已分派覆核工作"),
    "accept": ("Handover awaiting acknowledgment", "等候接更人確認"),
    "handover": ("Shift follow-up required", "仍有交更事項要跟進"),
    "review": ("Independent review required", "需要獨立覆核"),
    "escalated": ("Escalated for investigation", "已升級調查"),
    "returned": ("Returned to investigator", "已退回調查員"),
    "recheck": ("Decision needs reassessment", "原有決定需要重新覆核"),
    "approved": ("Approved, awaiting local closure", "已批准，等候本機結案"),
    "closed": ("Local case closed", "本機個案已結案"),
}
GATES = {
    "REQUIRED": ("Required checks", "必要檢查"),
    "COVERAGE": ("Time coverage", "時段覆蓋"),
    "CLAIMS": ("Supported claims", "陳述有證據支持"),
    "CITATIONS": ("Traceable citations", "引證可追溯"),
    "OBSERVED": ("No policy event observed", "未見政策指定事件"),
    "UNRESOLVED": ("No unresolved concerns", "沒有未處理疑點"),
    "DRAFT": ("Consistent draft", "草稿一致"),
}


def workflow_brief(view, options):
    def tr(en, hk):
        return hk if options.language == "zh-HK" else en

    def clock(value):
        tz = timezone(timedelta(hours=8 if options.zone == "HKT" else 0))
        return stamp(value).astimezone(tz).strftime("%Y-%m-%d %H:%M:%S")

    def table(title, columns, rows, limit):
        # Show totals and truncation instead of silently dropping later rules or work.
        if len(rows) > limit:
            title += tr(f" · first {limit} of {len(rows)}", f" · 共 {len(rows)} 項，列首 {limit} 項")
        return title, columns, rows[:limit]

    def passed(flag):
        return tr("Pass", "通過") if flag else tr("Hold", "暫緩")

    m = view["metrics"]
    before, now = m["original_quality"], m["quality"]

    def count(key, noun):
        return f"{m[key]} {noun}" + ("" if m[key] == 1 else "s")

    summary = tr(
        f"The replay covered {count('runs', 'execution')} across {count('rules', 'rule')}. "
        f"Review records matched {count('links', 'late event')} by ID and time. ",
        f"重播 {m['rules']} 條規則，共 {m['runs']} 次執行。覆核紀錄按事件編號及時間配對到 {m['links']} 個遲到事件。",
    )
    if before != now:
        summary += tr(
            f"Completeness changed from {before:g} to {now:g} out of 100. ",
            f"調查完整度由 {before:g} 分變為 {now:g} 分，滿分為 100 分。",
        )
    else:
        summary += tr(
            f"Completeness is unchanged at {now:g} out of 100. ",
            f"調查完整度維持在 {now:g} 分，滿分為 100 分。",
        )
    summary += tr(
        f"The case has {count('failed', 'failed check')} and {count('overdue', 'overdue task')}.",
        f"共有 {m['failed']} 項檢查未通過，{m['overdue']} 項工作逾期。",
    )
    checks = {
        "visibility": tr(
            f"Compare event visibility with execution times. Check {count('incomplete', 'incomplete export')} and {count('unknown_alerts', 'missing alert count')}.",
            f"比對事件可見時間及規則執行時間。{m['incomplete']} 份匯出未確認完整覆蓋，{m['unknown_alerts']} 次執行缺少警報數目。",
        ),
        "review": tr(
            f"Reconcile {count('changes', 'changed claim')} and {count('ambiguous', 'ambiguous event reference')} against the original receipts.",
            f"對照原始證據，核實 {m['changes']} 項結果有變的陳述和 {m['ambiguous']} 個有歧義的事件參照。",
        ),
        "ownership": tr(
            f"Verify the owner and deadline for {count('new_work', 'pending check')} and {count('omitted', 'omitted task')}.",
            f"核實負責人和期限。{m['new_work']} 項未通過的檢查有待交接，最近一更漏記了 {m['omitted']} 項未完成工作。",
        ),
    }
    if not (m["incomplete"] or m["unknown_alerts"]):
        checks["visibility"] = tr(
            "Compare search visibility with execution times. Check the trial against recorded alert counts.",
            "比對事件可供搜尋及規則執行的時間，再對照試算結果和實際警報數目。",
        )
    if not m["changes"] and not m["ambiguous"]:
        checks["review"] = tr(
            "Check the query interval, source coverage and citations for each claim.",
            "逐項核實查詢時段、來源覆蓋和陳述的引證。",
        )
    if not m["new_work"] and not m["omitted"]:
        checks["ownership"] = tr(
            "Verify the latest acknowledgment and confirm that every outstanding task has an owner.",
            "核對最近一次接更確認，並確保每項未完成工作都有負責人。",
        )
    if view["status"] == "recheck":
        checks["recheck"] = tr(
            "Obtain a new independent decision on the current case.", "請獨立覆核人就最新個案重新作決定。"
        )
    if view["decision"]["holds"]["gaps"]:
        checks["gap_cutoff"] = tr(
            "Advance the cutoff to review pending gap confirmations before approval.",
            "批准前請推進覆核截點，核對尚未納入的缺口確認紀錄。",
        )
    if m["deferred"]:
        checks["cutoff"] = tr(
            "Reassess the receipts outside this review cutoff before approval.",
            "批准前請重新評估現行覆核截止時間後收到的證據。",
        )
    rules = []
    outcomes = []
    for i, rule in enumerate(view["rules"], 1):
        runs = rule["runs"]
        rules.append(
            [
                f"R{i}",
                PROFILES[rule["profile"]][0],
                len(runs),
                sum(r["prediction"] == "LATE_ARRIVAL" for r in runs),
                sum(r["alerts"] or 0 for r in runs),
                sum(r["alerts"] is None for r in runs),
                tr("Full", "完整") if rule["coverage"] else tr("Partial", "未確認"),
            ]
        )
        c = rule["comparison"]
        outcomes.append(
            [
                f"R{i}",
                c[0]["minutes"],
                c[0]["matches"],
                c[1]["minutes"] if len(c) > 1 else "—",
                c[1]["matches"] if len(c) > 1 else "—",
                c[1]["repeat_event_hits"] if len(c) > 1 else "—",
            ]
        )
    gate_rows = []
    for key, label in GATES.items():
        next_step = "—"
        if key in view["pending"]:
            next_step = tr("To transfer", "待交接")
        elif key in view["covered"]:
            next_step = tr("Assigned", "已分派")
        gate_rows.append(
            [tr(*label), passed(view["previous_gates"][key]), passed(view["gates"][key]), next_step]
        )
    task_rows = [
        [
            f"T{i}",
            tr("Review", "覆核") if t["kind"] == "review" else tr("Follow-up", "跟進"),
            clock(t["due"]),
            len(t["refs"]),
            tr("Overdue", "逾期") if t["overdue"] else tr("Open", "未完成"),
        ]
        for i, t in enumerate(view["tasks"], 1)
    ]
    recent = view["shifts"][-5:]
    shift_rows = [
        [clock(s["time"]), len(s["open"]), len(s["omitted"]), len(s["resolved"]), len(s["issues"])]
        for s in recent
    ]
    sections = [
        [
            table(
                tr("01   MissedSignal / Replay", "01   MissedSignal / 重播"),
                [
                    tr("Rule", "規則"),
                    "SIEM",
                    tr("Runs", "執行"),
                    tr("Late", "遲到"),
                    tr("Alerts¹", "警報¹"),
                    tr("Unknown¹", "未知¹"),
                    tr("Export", "匯出"),
                ],
                rules,
                6,
            ),
            table(
                tr("Modeled matches by lookback (minutes)", "按回溯分鐘比較模擬命中"),
                [
                    tr("Rule", "規則"),
                    tr("Base", "原設定"),
                    tr("Hits", "命中"),
                    tr("Trial", "試算"),
                    tr("Hits", "命中"),
                    tr("Repeat hits", "重複計入"),
                ],
                outcomes,
                6,
            ),
            (
                tr("¹ Recorded alerts exclude unknown counts", "¹ 已記錄警報不包括數目未知的執行"),
                [
                    tr("Recorded alerts", "已記錄警報"),
                    tr("Runs without a count", "缺少警報數目的執行"),
                    tr("Estimated rules", "採用估算的規則"),
                ],
                [[m["alerts"], m["unknown_alerts"], sum(x["estimated"] for x in view["rules"])]],
            ),
        ],
        [
            (
                tr("02   ClosureLens / Review", "02   ClosureLens / 覆核"),
                [
                    tr("Window start", "時段開始"),
                    tr("Window end", "時段結束"),
                    tr("Reviewed", "初次覆核"),
                    tr("Cutoff", "資料截至"),
                ],
                [[clock(view[x]) for x in ("start", "end", "reviewed", "as_of")]],
            ),
            (
                tr("Evidence checks", "證據檢查"),
                [
                    tr("Requirement", "要求"),
                    tr("At review", "初次覆核"),
                    tr("Now", "現時"),
                    tr("Work", "工作"),
                ],
                gate_rows,
            ),
            (
                tr("Independent evidence", "獨立證據"),
                [
                    tr("Receipts in scope", "範圍內證據"),
                    tr("Received later", "其後收到"),
                    tr("Changed claims", "結果有變的陳述"),
                    tr("Blockers", "結案障礙"),
                ],
                [
                    [
                        sum(e["included"] for e in view["evidence"]),
                        len(view["received_later"]),
                        m["changes"],
                        m["blockers"],
                    ]
                ],
            ),
        ],
        [
            (
                tr("03   ShiftTrace / Latest five shifts", "03   ShiftTrace / 最近五更"),
                [
                    tr("Shift time", "交更時間"),
                    tr("Open", "未完成"),
                    tr("Omitted", "漏記"),
                    tr("Resolved", "已處理"),
                    tr("Issues", "問題"),
                ],
                shift_rows,
            ),
            table(
                tr("Outstanding work by deadline", "按期限排列的未完成工作"),
                [
                    tr("Item", "項目"),
                    tr("Type", "類別"),
                    tr("Due", "到期時間"),
                    tr("Refs", "引證"),
                    tr("State", "狀態"),
                ],
                task_rows,
                5,
            ),
            (
                tr("Decision and ownership", "決定及責任"),
                [
                    tr("Shift cutoff", "交更資料截至"),
                    tr("Accepted", "已接更"),
                    tr("Decisions", "決定次數"),
                    tr("Status", "進度"),
                ],
                [
                    [
                        clock(view["shift_as_of"]),
                        tr("Yes", "是") if view["acknowledged"] else tr("No", "否"),
                        len(view["decisions"]),
                        tr(*STATUS[view["status"]]),
                    ]
                ],
            ),
        ],
    ]
    if view["studies"]:
        summary += overview(view["studies"], tr, checks, m["study_work"])
        sections.extend(analysis_pages(view["studies"], tr, clock))
    graph = view["graph"]
    title = tr("Investigation graph", "調查關聯圖")
    events = graph["events"]
    timing = graph["timing"]
    if timing:
        def event_clock(index):
            node = events[index]
            receipt = view["evidence"][node["refs"][0]]
            return clock(receipt["rows"][node["row"]]["time"])

        seconds = timing["seconds"]
        if seconds > 0:
            gap = (
                tr(f"{int(seconds // 60)} min", f"{int(seconds // 60)} 分鐘")
                if seconds % 60 == 0
                else tr(f"{seconds} s", f"{seconds} 秒")
            )
            summary += tr(
                f" The first paired delivery preceded the first observed sign-in by {gap}. Check earlier sessions.",
                f"首筆配對送達紀錄比首個觀察到的登入早 {gap}，請核對更早的工作階段。",
            )
        title += tr(" · Time order alone cannot prove cause", " · 先後次序不能證明因果")
        columns = [
            tr("First paired delivery", "首筆配對送達"),
            tr("First observed sign-in", "首筆成功登入"),
            tr("Events", "事件"),
            tr("Replay links", "重播配對"),
            tr("Unpaired mail", "未配對郵件"),
        ]
        values = [
            event_clock(timing["delivery"]), event_clock(timing["login"]),
            len(events), graph["replay_links"], graph["missing_receipts"],
        ]
    else:
        columns = [
            tr("Linked tools", "已連結工具"), tr("Unique events", "獨立事件"),
            tr("Replay links", "重播配對"), tr("Ambiguous joins", "配對有歧義"),
            tr("Unpaired mail", "未配對郵件"),
        ]
        values = [
            m["analyses"] + 3, len(events), graph["replay_links"],
            graph["ambiguous"], graph["missing_receipts"] if "ExposureLedger" in view["studies"] else "—",
        ]
    sections[1].append((title, columns, [values]))
    return dict(
        title=tr("SOC investigation workflow", "SOC 調查流程"),
        summary=summary,
        status=tr(*STATUS[view["status"]]),
        checks=checks,
        metrics=[
            (tr("Late runs", "遲到影響的執行"), m["late_runs"]),
            (tr("Linked events", "已配對事件"), m["links"]),
            (tr("Completeness", "調查完整度"), f"{now:g}/100"),
            (tr("Open work", "未完成工作"), m["open"]),
        ],
        limit=tr(
            "Replay is context only. A score cannot authorize closure. Times are retained. No changes were sent to any SIEM or ticketing system.",
            "重播只供參考。分數不能代替人工結案批准。報告保留時間，沒有向 SIEM 或工單系統發出變更。",
        ) + (" " + checks["gap_cutoff"] if "gap_cutoff" in checks else ""),
        sections=sections,
    )
