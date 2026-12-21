# SOC investigation workflow

Run one investigation from a scheduled detection through evidence review, shift ownership and a human closure decision. The [dashboard](http://127.0.0.1:8766/workflow) shares the ClosureLens process on loopback. It makes no changes to a SIEM, ticket or rule.

[Set up the local app](RUNBOOK.md) · [Eight-tool walkthrough](EIGHT_TOOLS.md) · [Late sign-in demo](INTERVIEW.md) · [API and integrity checks](INTEGRATION.md) · [Saved cases](workflow_samples) · [English PDF](samples/workflow/eight-en.pdf) · [繁體中文 PDF](samples/workflow/eight-zh-HK.pdf)

## Quick start

For a rehearsal, open **Interview demo** in the top bar. [Interactive interview mode](EIGHT_TOOLS.md#interactive-interview-mode) follows one synthetic case in an isolated tab and supports an [offline copy](samples/workflow/ClosureLens-Interview.html). The regular workspace below is for reviewing and applying changes to a case.

1. Install the [pinned requirements](requirements.txt) in a Python 3.12+ environment and run `python app.py` from this directory. Windows users can run `Start.cmd`. The browser bundle is included.
2. Open `http://127.0.0.1:8766/workflow`. The default exercise links all eight tools. [LAB-001](http://127.0.0.1:8766/workflow?case=01-late) loads the original three-stage exercise directly. Select a point on the timeline. Use the left and right arrow keys to move between instants. A selector distinguishes events at the same time. The axis compresses elapsed time. Select UTC or HKT to inspect exact timestamps.
3. Choose **Review** to compare the same claims at the original and current receipt cutoffs. Use **Handover** to prepare work for a named owner. **Preview** recalculates all engines. **Apply changes** replaces only the active in-memory file. **Cancel** discards the proposal.
4. Use **Save snapshot** to retain raw inputs, review decisions, shift notes, proof references and a change log. Save before refreshing, switching or closing the tab. **Import cases → Resume a workflow snapshot** restores a saved file. The app has no case database or automatic save.

**香港繁體中文**　啟動 ClosureLens 後，到 [統一調查總覽](http://127.0.0.1:8766/workflow) 選擇「繁中」。左、右方向鍵可以轉換時間點。規則重播、覆核收件、專項分析及交更分行顯示。時間軸按先後次序排列，間距已壓縮。「預覽」會重算結果，「套用變更」才會取代目前個案。離開前請按「儲存快照」。快照含原始資料，請留在受信任的本機環境。

## Five exercises

Select the case name above the case ID, or download the JSON links and import them. All example times below are UTC.

| Synthetic input | What to inspect |
|---|---|
| [LAB-008 · finance mailbox](workflow_samples/05-soc.json) | Start here. Compare the QRadar and Elastic timelines for AR-11, then inspect the Sentinel mailbox change and two Splunk alerts. E2 and E3 count as one sign-in. Follow the two confirmed deliveries, one matching mail receipt and four failed checks into **Analyses**. |
| [LAB-001 · late evidence](workflow_samples/01-late.json) | EV-01 occurred at 10:01. Its visibility and independent receipt E2 are both at 10:08. The 10:05 run missed it. The trial predicts one later match. C0 changes from supported to contradicted, completeness falls from 100 to 75, and three checks await transfer. |
| [LAB-015 · shared source](workflow_samples/02-mixed.json) | QRadar, Sentinel and Splunk supply seven executions across three rules. Inspect their overlapping dependency, one failed execution and the MFA coverage gap. Changing one trial leaves the other rules intact. |
| [LAB-003 · ready for review](workflow_samples/03-clear.json) | An independent reviewer can approve a clean case. The acknowledged owner then records a local closing shift. A later correction can invalidate the decision. |
| [LAB-004 · lost context](workflow_samples/04-carry.json) | Three items remain open, two have disappeared from notes and two are overdue. The latest native shift says closed. The integrated workflow holds closure until the work and proof have been reconciled. |

The starting review and the current assessment evaluate the **current** claims at two evidence cutoffs. After editing a claim, both assessments recalculate. Keep the earlier snapshot for an exact comparison of edits.

### Close and reassess

On LAB-003 use **Review → Record decision**. Choose **Approve local closure**, enter a different reviewer from Analyst A, supply a rationale and confirm the checks. Apply the proposal. In **Handover → Close local case**, enter Blue, a new shift ID, a timestamp later than the shift and recorded approval, and the reason. The final shift cites an explicit receipt for that approval. The receipt does not count as security evidence.

To exercise reassessment, return to **Review → Add evidence** and use Generic, authentication, a new receipt ID E2 and the original interval. Enter the following synthetic CSV. Set receipt time to `2026-12-01T10:17:00Z` and cutoff to `2026-12-01T10:19:00Z`. Confirm scope, preview and apply. The new observation invalidates the earlier decision. The prior approval and closing shift remain in the history.

```csv
id,time,action
EV-01,2026-12-01T10:01:00Z,success
```

**覆核及結案**　所有必要檢查、證據時段、陳述、引證、政策指定事件、未處理疑點和草稿都要符合要求。評分只反映完整度。即使分數達 100，如果有未核實的交更事項、尚未計入的相關證據或需要跟進的政策事件，仍不能批准。覆核人須有別於調查員。接更、處理工作及結案均須明確確認。姓名由操作人員自行申報，沒有身分驗證或數碼簽署。

## Bring in your own data

Use approved exports for **one tenant, subject and case ID**. The person importing the data must verify scope, time semantics, export completeness and provenance. Case identifiers are compared exactly. Use UTC or explicit offsets on timestamps, UTF-8 files and stable string event IDs.

| Import cases option | Required inputs |
|---|---|
| Start from a SIEM export | Event rows, a literal field/value count rule, execution history, scope, investigator, owner, severity, policy, review interval and analyst-stated counts. |
| Start from a MissedSignal case | A native detection case or scoped packet, plus the review and shift setup above. Use this path for richer predicates and related rules. |
| Combine three stages and optional analyses | Three matching primary cases or packets, plus up to five scoped analysis packets. A review containing a mail assessment needs its matching ExposureLedger input and shift history. Findings and drafts cannot substitute for cases. |
| Resume a workflow snapshot | A `soc-workflow/v1` or `soc-workflow/v2` file. All linked tools are recomputed on open. |
| Try a synthetic case | One bundled exercise, with no case uploads or credentials. |

**偵測及證據**　可直接匯入 SIEM 匯出資料和規則執行紀錄，或合併三個工具的個案。請先確認租戶、個案編號、調查對象及時段。新個案要由分析員申報數目，並獨立提交證據。不能用偵測重播填補證據缺口。匯出資料不完整時，系統會保留限制。

## Connect the other five tools

**Analyses → Link files** accepts one scoped stage per analysis in a single preview. You can also pick one tool and supply its native case, then type the active investigation ID. Analysis case IDs stay independent. A matching identifier alone cannot verify account ownership or time coverage. Use **Reports → Analysis files** to return a case to the source application. The [eight-tool guide](EIGHT_TOOLS.md) explains what the tools share.

**Import SIEM data** replaces one supported table in an existing, scoped analysis. Review each mapping and time field before confirming. Other tables and scenario settings remain in place. Use a new case to change the whole input set. Some incomplete exports are rejected and require a fresh search. Missing warnings alone cannot establish complete data.

**專項分析**　按「連結檔案」可一次匯入最多五份專項階段檔，亦可以指定工具，再輸入主個案編號匯入一份原生個案。若只需更新個別資料表，可選「匯入 SIEM 資料」。請先儲存舊快照，核對欄位、時間和覆蓋範圍，再預覽變更。

## Handover and queue

For LAB-001, open **Handover → Prepare handover** before correcting claims. Enter Gold, S2, `2026-12-01T13:00:00Z`, a deadline of `2026-12-01T19:00:00Z`, a note and the scope confirmation. The preview lists three proposed tasks. Confirm, then use **Accept shift** as Gold. Record a proof ID, source, event and receipt times, resolution time and reason to resolve supported work. Correct a failing gate first. Open work keeps its existing ID, references and deadline even if it was missing from the latest notes.

Open **Queue → Load examples** to review five cases at once. Filter by SIEM, state, analysis, mail follow-up or analyses that require rebuilding. You can also select up to 20 workflow snapshots for one tenant, one revision per case ID. The combined request limit is 4 MB. The queue lists overdue and omitted work first. Each file retains its own cutoff. Filters affect the table only. Selecting a row opens a preview. Updating the active case does not silently rewrite the queue. Save the case, then reload the files to update the list.

![Five synthetic cases ranked by review need](samples/workflow/queue.png)

**交更及佇列**　交更前先核對範圍、接更人、新工作期限及舊工作引證。已確認接更不等於工作已完成。若同一問題在完成後再出現，系統會保留原本的完成紀錄，再開新工作。載入佇列時，每個租戶分開處理，每個個案只選一個版本。「佇列」的報告包括所有已選檔案，篩選只改變畫面。

## Reports and private files

**Reports** produces a masked [English HTML](samples/workflow/eight-en.html) or [香港繁體中文 HTML](samples/workflow/eight-zh-HK.html) and optional PDFs. Choose full, executive or technical detail. The report keeps timestamps and aggregates. Case aliases and counts can still identify someone in a small team. Check before sharing. The queue supports its own English and Chinese reports.

The dashboard runs with AI off. To opt in, configure an existing [local provider](RUNBOOK.md#optional-on-device-ai) and check the summary option. The provider receives numeric metrics and predefined keys. The only accepted response highlights one existing priority. Unavailable or unexpected output leaves the standard report intact. Confirm that the provider itself uses a local model.

**Save snapshot**, stage packets, **Native case files** and **Analysis files** are unmasked. Store them separately from source control. Only share authorized exports. Never enter secrets, API keys or company data into the included examples. Keep the service on the local machine. No authentication, shared storage or automatic ticket update is provided.

**報告及私隱**　報告支援英文及香港繁體中文，可選 UTC 或香港時間。報告會保留時間和統計數字，分享前請再核實。快照、階段檔和原生 JSON 包含未遮蔽的資料。預設毋須 AI，啟用本機模型後只可選取既有覆核重點，不能更改分析結果。

## Multi-SIEM input

The [format guide](RUNBOOK.md#import-contract) covers QRadar, Microsoft Sentinel, Splunk, Elastic, OpenSearch, Wazuh, Google SecOps, ArcSight, Graylog, Sumo Logic, Generic and Custom. Presets describe file shapes. They do not run live searches or vendor rule languages. The custom replay profile requires an explicit `time` mapping. The field editor accepts literal column names and dotted paths. Select either a records path or a Sentinel table.

For a **new Splunk exercise**, use `outcome` equal to `success`, threshold 1, lookback 5 minutes and the two CSV blocks below. Verify coverage only when justified. Choose suspicious-login and explicitly enter the two analyst counts. Use the interval 10:00–10:05 UTC, reviewed at 10:06, cutoff 10:15 on 1 December 2026. Independent review exports still need to be added.

```csv
id,_time,available,outcome
EV-01,1796119260,2026-12-01T10:08:00Z,success
```

```csv
at,end,status,alerts,ticket
2026-12-01T10:05:00Z,2026-12-01T10:05:00Z,ok,0,
2026-12-01T10:10:00Z,2026-12-01T10:10:00Z,ok,0,
```

- The detection query covers `(start, end]`. The review covers `[start, end)`. Execution status can be `ok`, `failed`, `suppressed` or `unknown`. A blank alert count is unknown. Recorded zero is a separate outcome. The optional `ticket` field takes true or false.
- An event's occurrence, ingestion and first search visibility can differ. Supply the latter as `available`. A trial changes a prediction only. Replacing events replaces that rule's mapping and clears estimated visibility. Inspect raw vendor fields before accepting a new mapping.
- An evidence receipt declares its source, time range, receipt time, query status and normalized event actions. Supply a zero-result export as CSV headers or an empty JSON array. Partial or truncated queries do not establish complete coverage. A late-event link needs the exact ID and time in one review source. Ambiguous or generated IDs cannot establish the link.
- Use **Advance cutoff** to reassess already supplied evidence that arrived later. The shift cutoff cannot precede the review cutoff. Historical decisions use the server's actual UTC clock when previewed. Do not backdate decisions into simulated future shifts.

See the vendor descriptions of [Log Analytics tables](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/api/response-format), [Splunk search responses](https://help.splunk.com/en/splunk-enterprise/rest-api-reference/10.6/search-endpoints/search-endpoint-descriptions) and [Elasticsearch search results](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search) when mapping an export.
