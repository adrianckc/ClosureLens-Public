# What changed after the analyst's review?

**Synthetic, offline exercise · 合成資料，離線重播**　Use this checkout with [the app dependencies](../README.md#reproduce-a-changed-verdict). No account, agent, live SIEM or model is involved. Installation may require network access. For normalized case JSON alone, see the smaller [Python package](ENGINE.md).

## A case you can check by hand

The analyst reviewed 10:00–10:05 UTC at 10:06. E0 and E1 reported complete results with no successful sign-in and no MFA denial. A partial authentication export E2 arrives at 10:08. The review cutoff is now 10:15. Which statements still hold?

| Question | Evidence to check | Expected result |
| --- | --- | --- |
| What was recorded? | `trace.facts` and the linked `trace.receipts` | One success at 10:01, receipt E2 at 10:08. No additional MFA event. |
| What does it change? | `previous.claims`, `trace.judgments` and `changes` | C0 changes from SUPPORTED to CONTRADICTED. C1 stays SUPPORTED. |
| What is missing? | `trace.missing.uncited` | C0 cites E0. It omits EV-01. Attaching E2 alone cannot make a zero count true. |
| Why two blockers? | `blockers` and `gates` | Both the incorrect count and the observed sign-in require attention. A corrected count still leaves an indicator to investigate. |
| Can anyone sign off? | `review.state`, `review.holds` and all gates | No. A human must resolve the findings. Neither a score nor an AI summary approves a case. |

Run these commands with the prepared interpreter from the repository root.

```sh
python app.py "examples/01 Late evidence.json"
python app.py "examples/06 Control.json"
python -m unittest -v test_integrity.Integrity.test_documented_csv_replays_the_json_case_without_a_server
```

The control has no late receipt. Both claims are supported, zero change, zero blockers, decision pending. No investigator is assumed. The last command imports [one CSV row](fixtures/late-sign-in.csv) into this control through the in-process API. It compares the counts, claim results, changes, gates and blockers with [the JSON example](../examples/01%20Late%20evidence.json). The two case IDs and hashes differ by design.

## Rebuild it with the import API

Run the following Python from the checkout root with the full app dependencies. This calls the same application function locally. It writes no case file.

```python
import json
from pathlib import Path
from app import load_export
from formats import Upload

case = json.loads(Path("examples/06 Control.json").read_text(encoding="utf-8"))
upload = Upload(
    target="evidence",
    profile="generic",
    data=Path("docs/fixtures/late-sign-in.csv").read_text(encoding="utf-8"),
    settings=dict(
        id="E2", source="authentication", start=case["start"], end=case["end"],
        received="2026-12-01T10:08:00Z", status="partial",
    ),
)
result = load_export(case, upload)
print(result["audit"]["rows"], result["review"]["metrics"])
print(result["review"]["trace"]["missing"])
```

The HTTP equivalent is a JSON object with keys `case` and `upload` at `POST /import` on loopback with `X-Local-Review: 1`. Use `GET /schema` for the case fields. The normalized case is a JSON object. A raw vendor export or CSV requires the host importer, an explicit profile, named field mapping where needed, source, interval, receipt time and result status. Use UTF-8 and offset-aware times. Windows PowerShell 5 redirection can change encoding. Prefer the CLI's `--out new-file.json` for saved findings. Output JSON is unmasked.

- For generic CSV use `id,time,action` with one header row. Generic JSON accepts an array of objects with those fields. An empty table needs matching columns. An explicitly supplied empty array has no schema to check. A zero-row result still depends on the analyst's assertion of completeness.
- Time windows include the start and exclude the end. Failed or unavailable searches cannot supply observations or valid citations. Truncated and partial data can establish a positive observation. They cannot establish complete coverage. Inspect warnings before applying.
- Match the same logical source and stable event ID only within a single subject, tenant and case. Verify that identity outside the tool. Two profiles may carry the same event. Different identifiers stay separate. A conflicting action or instant for the same identity fails validation.
- `trace.missing.intervals` lists missing coverage by source. `citation_intervals` lists complete coverage absent from the **cited** receipts by claim. Separate `review.holds` count known in-scope receipts and gap confirmations after the cutoff. A return or escalation may still be recorded. Advance the cutoff only after checking the material.
- Use the input and import digests to compare local snapshots. Preserve the export separately. A hash, a declared profile and a self-entered name cannot authenticate the evidence. Masked reports still require review before sharing.

## How the pieces fit

```mermaid
flowchart LR
    J[Normalized case JSON] --> C[closurelens_review]
    S[Synthetic CSV or JSON exports] --> A[Host adapters and validation]
    A --> C
    C --> T[Claims, receipts, gaps and holds]
    T --> R[Human reviewer]
    T --> B[Masked English or zh-HK report]
    T --> W[Dashboard and graph]
    U[Seven pinned local engines] --> W
    W --> H[Analyst-confirmed follow-up]
    H --> R
    T -. optional aggregate only .-> L[Local AI explanation]
```

The [workflow diagram](../INTEGRATION.md) covers the eight tools. Test the supplied [four-profile graph](../INVESTIGATION_GRAPH.md) with `python -m unittest -v test_integrity.Integrity.test_dashboard_findings_match_the_four_profile_graph_and_standalone_review`. Four simulated receipts from QRadar, Sentinel, Splunk and Elastic yield three distinct events. Timing and exact matches alone cannot establish causality.

## 香港繁體中文

先執行上面的三行指令。第一次重播會看到 10:01 的成功登入延至 10:08 才收到。第二次是沒有這份紀錄的對照個案，兩項陳述都有依據，但仍待人手覆核。第三次會從 CSV 匯入同一筆紀錄，核對兩種輸入得出的判斷是否一致。兩個個案的識別碼不同，所以不應要求摘要值相同。

在介面選擇「證據脈絡」，先分開事件時間及證據接收時間，再看每項陳述引用了哪些紀錄。整體來源覆蓋完整，個別陳述仍可能漏引部分時段。把成功登入次數改為一，亦未能解釋該次登入。分析員仍須查證原因，不能據此推斷帳戶已被入侵或自動結案。

四平台只模擬匯出格式。相同來源及事件編號的登入只計一次，時間或動作互相矛盾會拒絕輸入。先在工具外核實來源、租戶、使用者及匯出範圍。資料不完整時不要選擇「完整」。切勿使用公司資料、個人資料、真實事件或憑證。
