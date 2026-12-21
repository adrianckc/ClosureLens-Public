"""Prioritize a bounded, single-tenant set of saved workflow files. No storage or live SLA clock."""

from collections import Counter
from datetime import timedelta, timezone
from pydantic import Field, ValidationError

from formats import PROFILES, Strict
from reporting import Options
from .brief import STATUS
from .core import analyze, stamp, unpack

# A transparent reading order for this worklist. It never overrides severity or disposition.
ORDER = [
    "overdue",
    "omitted",
    "recheck",
    "escalated",
    "accept",
    "returned",
    "mail",
    "evidence",
    "handover",
    "assigned",
    "review",
    "approved",
    "closed",
]
SEVERITY = ["critical", "high", "medium", "low"]
REASONS = {"overdue": ("Overdue work", "工作逾期"), "omitted": ("Missing work", "交更漏記"), **STATUS}


class Files(Strict):
    documents: list[str] = Field(min_length=1, max_length=20)


class QueueReport(Files):
    options: Options


def triage(files):
    rows = []
    keys = set()
    tenant = None
    first = last = None
    profiles = Counter()
    for index, raw in enumerate(files.documents):
        try:
            snapshot = unpack(raw)
            w = snapshot.workspace
            if tenant is None:
                tenant = w.tenant
            if tenant != w.tenant:
                raise ValueError("Use one tenant per queue")
            if w.detection.get("case_id") in keys:
                raise ValueError("Choose a single revision per case ID")
            v = analyze(w).view
        except ValidationError:
            raise ValueError(f"File {index + 1} has an invalid workflow structure") from None
        except ValueError as exc:
            raise ValueError(f"File {index + 1} could not be included. " + str(exc)[:125]) from None
        keys.add(v["case_id"])
        m = v["metrics"]
        cutoff = stamp(v["shift_as_of"])
        first = min(cutoff, first) if first else cutoff
        last = max(cutoff, last) if last else cutoff
        reason = "overdue" if m["overdue"] else "omitted" if m["omitted"] else v["status"]
        profiles.update(v["profiles"])
        rows.append(
            dict(
                index=index,
                revision=snapshot.sha256,
                case_id=v["case_id"],
                profiles=v["profiles"],
                owner=v["owner"],
                status=v["status"],
                reason=reason,
                severity=v["severity"],
                quality=m["quality"],
                failed=m["failed"],
                overdue=m["overdue"],
                open=m["open"],
                pending=m["new_work"],
                analyses=list(v["studies"]),
                mail_hold=v["mail_hold"],
                stale_analyses=sum(t["stale"] for t in v["studies"].values()),
                followups=m["study_work"],
                omitted=m["omitted"],
                cutoff=v["shift_as_of"],
                due=v["tasks"][0]["due"] if v["tasks"] else None,
            )
        )
    rows.sort(
        key=lambda r: (
            ORDER.index(r["reason"]),
            SEVERITY.index(r["severity"]),
            stamp(r["due"]).timestamp() if r["due"] else float("inf"),
            r["case_id"],
        )
    )
    totals = dict(
        cases=len(rows),
        overdue_cases=sum(r["overdue"] > 0 for r in rows),
        unassigned_checks=sum(r["pending"] for r in rows),
        pending_approval=sum(r["status"] == "review" for r in rows),
        open_tasks=sum(r["open"] for r in rows),
        failed_cases=sum(r["failed"] > 0 for r in rows),
        omitted=sum(r["omitted"] for r in rows),
        stale=sum(r["status"] == "recheck" for r in rows),
        closed=sum(r["status"] == "closed" for r in rows),
        connected_cases=sum(bool(r["analyses"]) for r in rows),
        mailbox_checks=sum(r["mail_hold"] for r in rows),
        study_work=sum(r["followups"] for r in rows),
        stale_analyses=sum(r["stale_analyses"] for r in rows),
    )
    return dict(
        tenant=tenant,
        rows=rows,
        metrics=totals,
        profiles=dict(profiles),
        first=first.isoformat(),
        last=last.isoformat(),
    )


def queue_brief(result, options):
    def tr(en, hk):
        return hk if options.language == "zh-HK" else en

    def clock(raw):
        if not raw:
            return "—"
        tz = timezone(timedelta(hours=8 if options.zone == "HKT" else 0))
        return stamp(raw).astimezone(tz).strftime("%Y-%m-%d %H:%M")

    m = result["metrics"]
    headings = [
        tr("File", "檔案"),
        tr("Review first", "優先跟進"),
        tr("Failed", "未通過"),
        tr("Open", "待辦"),
        tr("Overdue", "逾期"),
        tr("Next deadline", "最早期限"),
    ]
    rows = [
        [
            f"F{r['index'] + 1:02d}",
            tr(*REASONS[r["reason"]]),
            r["failed"],
            r["open"],
            r["overdue"],
            clock(r["due"]),
        ]
        for r in result["rows"]
    ]
    pages = [[(tr("Review order", "覆核次序"), headings, rows[i : i + 8])] for i in range(0, len(rows), 8)]
    profile_counts = [[PROFILES[k][0], n] for k, n in sorted(result["profiles"].items())]
    pages.append(
        [
            (
                tr(
                    "Cases per profile · a case can span profiles",
                    "按格式統計個案 · 同一個案可涉及多種格式",
                ),
                [tr("Profile", "匯出格式"), tr("Cases", "個案")],
                profile_counts,
            )
        ]
    )
    if m["connected_cases"]:
        pages.append(
            [
                (
                    tr("Analyses across saved investigations", "各已儲存個案的專項分析"),
                    [
                        tr("Cases with analyses", "已連結分析的個案"),
                        tr("Mailbox checks", "待核實郵件"),
                        tr("Open follow-ups", "未完成跟進"),
                        tr("Rebuild", "需重建分析"),
                    ],
                    [[m["connected_cases"], m["mailbox_checks"], m["study_work"], m["stale_analyses"]]],
                ),
                (
                    tr("Cases per linked analysis", "按專項分析統計個案"),
                    [tr("Analysis", "分析"), tr("Cases", "個案")],
                    [
                        [k, v]
                        for k, v in sorted(
                            Counter(name for row in result["rows"] for name in row["analyses"]).items()
                        )
                    ],
                ),
            ]
        )
    return dict(
        title=tr("SOC case queue", "SOC 個案佇列"),
        status=tr("Saved investigations", "已儲存調查"),
        summary=tr(
            f"Of {m['cases']} cases, {m['failed_cases']} have failed checks, {m['overdue_cases']} have overdue work and {m['closed']} are closed locally.",
            f"共 {m['cases']} 宗個案。{m['failed_cases']} 宗有未通過的檢查，{m['overdue_cases']} 宗有逾期工作，{m['closed']} 宗已在本機結案。",
        ),
        checks={
            "ownership": tr(
                "Verify owners for overdue and omitted work first.", "先核實逾期及漏記工作的負責人。"
            ),
            "freshness": tr(
                "Review each file's cutoff and renew any stale decisions.",
                "逐一核實截止時間，重新覆核失效的決定。",
            ),
            "transfer": tr(
                "Assign outstanding checks after reviewing each case.", "逐宗覆核，再分派待跟進的檢查。"
            ),
        },
        metrics=[
            (tr("Open tasks", "未完成工作"), m["open_tasks"]),
            (tr("To transfer", "待交接檢查"), m["unassigned_checks"]),
            (tr("Omitted work", "漏記工作"), m["omitted"]),
            (tr("Reassess", "重新覆核"), m["stale"]),
        ],
        limit=tr(
            "Files are numbered in selection order. Each file uses its own shift cutoff. Cutoffs span ",
            "檔案按選取次序編號。各檔案按其交更截止時間計算，截止時間範圍為 ",
        )
        + clock(result["first"])
        + " – "
        + clock(result["last"])
        + ".",
        sections=pages,
    )
