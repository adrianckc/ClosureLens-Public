# Investigating a suspected mailbox forward

**Question for the interviewer**　Two messages reached an external destination. Which delivery can we match to an independent review receipt, and what should the next shift verify?

[Setup](RUNBOOK.md) · [Open the dashboard](http://127.0.0.1:8766/workflow?case=05-soc) · [Synthetic snapshot](workflow_samples/05-soc.json) · [English PDF](samples/workflow/eight-en.pdf) · [香港繁體中文 PDF](samples/workflow/eight-zh-HK.pdf) · [API contract](INTEGRATION.md)

Run `python app.py` from ClosureLens after installing the [pinned requirements](requirements.txt). Windows users can run `Start.cmd`. Open `http://127.0.0.1:8766/workflow`. Only ClosureLens needs to run. Leave local AI off. The case selector above the case ID restores the bundled exercises. Save a snapshot before replacing a case.

## Interactive interview mode

Choose **Interview demo** in the dashboard, [start the English interview](http://127.0.0.1:8766/workflow/interview?lang=en&zone=UTC) or [開啟廣東話示範](http://127.0.0.1:8766/workflow/interview?lang=zh-HK&zone=HKT). For an interview away from your machine, download [ClosureLens-Interview.html](samples/workflow/ClosureLens-Interview.html) as a file and open it in a desktop browser with JavaScript enabled. The single file contains the same exercises, notes and 28 pre-rendered report variants. It needs no server, model, credentials or network.

The guided mode always opens the built-in finance mailbox. The dashboard passes only language and time zone. A private case, queue and pending edits stay in their original tab. **Inspect original** in the hosted demo opens a fresh copy of the underlying LAB-008 stage. Rehearsal choices stay in the demo tab until restart or reload.

| Elapsed | Action | Point to make |
|---|---|---|
| 0:00 | **MissedSignal** · Try 5 and 10 minutes in QRadar. Compare Sentinel and Splunk, then try both windows in Elastic. | QRadar recovers AR-11. Elastic already saw it, so extending the window repeats the hit. The unique event count stays at one. Only Splunk records alerts. |
| 0:35 | **ClosureLens** · Keep Elastic selected and move from original review to later cutoff. | Follow AR-11 through E3 to C2. E2 and E3 describe the same sign-in. One observation contradicts a count of zero. Two claims change across the case. E1 still has partial mail coverage. |
| 1:00 | **ExposureLedger** · Compare M02 and M06. | Both have delivery traces. Only M02 matches E1. Keep the missing independent receipt visible. |
| 1:30 | **BlockImpact** · Advance three days. Keep the owner check selected. | An exact domain match overlaps 57 allowed connections. Check the exception, expiry and service owner. No block is sent. |
| 2:00 | **SightImpact** · Compare 7, 30 and 90 days. | With Identity at 100% sampling, 30 days keeps all 11 modeled asset and detection technique pairs at HK$21.60 below the monthly baseline. This alone cannot establish a historical cause. |
| 2:25 | **QueueTwin** · Add one L2. Then inspect the surge drill. | Two recorded alerts clear under the stated assumptions. The separate 114-arrival workload has 27 unfinished items. |
| 2:50 | **SecondLook** · Decide, reveal the cue and decide again. | The observations stay fixed. One pair cannot establish bias. Practice decisions never become evidence. |
| 3:15 | **ShiftTrace** · Assign to Gold, accept and add proof. | Four checks and two follow-ups become six tasks. Proof clears one mail task. Four checks still prevent approval. Reset the transfer and deselect the service-owner check to try the five-task branch. |
| 3:50 | **Wrap-up** · Download the masked report. | It covers the original case, including its original training pair, at the selected transfer stage. Other trial settings and personal practice answers are excluded. |

**How to explain the timing**　The sign-in happens at 10:01 UTC. Elastic receives it at 10:02 and can search it at 10:04. QRadar receives it at 10:03 and can search it at 10:08. Ask which system could see it at 10:05. With a ten-minute lookback, both systems match AR-11 at 10:10. Only Elastic matched it at 10:05 as well. Check alert logs and suppression settings before attributing a cause.

**Compare export formats** uses the same QRadar times for all 12 parsers to isolate field mapping. Return to the four SIEM buttons to compare the synthetic execution histories.

**Present privately**　Keep the repository and runnable files on your device. Share only the demo tab, let the interviewer pick a window and operate it yourself. The offline file contains front-end code, notes and all report variants. For a follow-up, send a single attributed screenshot if appropriate. A watermark can identify the source but cannot prevent recording.

**Presentation controls**　Start or pause the optional four-minute clock. Zero leaves the current screen in place. Choose a tool directly, use **← / →**, or press **Home / End** to jump to the first screen or wrap-up. **N** opens presenter notes in the same window, including a question with a hidden answer. **Esc** dismisses the panel. For notes away from the projector, print the [two-page cue sheets](samples/workflow/Interview-Cues.pdf) in advance. The desktop layout also offers full screen where supported.

**Reports**　Choose English or 香港繁體中文 and UTC or HKT. The offline edition saves HTML that you can print to PDF. The hosted edition adds [direct PDF generation](RUNBOOK.md#outputs) and an optional, unchecked local-model selection when configured. Only numeric aggregates and fixed priority choices reach the provider. The case remains open throughout this exercise.

**面試操作**　在總覽按「面試示範」會另開 LAB-008，不會讀取手上的調查。用左右方向鍵逐步展示，或直接選工具。按 **N** 開啟講稿和追問，投影時對方亦會看見。建議先列印[中英文提示紙](samples/workflow/Interview-Cues.pdf)。如果要在面試場地離線使用，預先下載並試開[單檔版](samples/workflow/ClosureLens-Interview.html)。最後可把已遮蔽的 HTML 報告列印成 PDF。選擇的交更進度會反映在報告內，其他試算選項及個人練習答案不會改動原本的分析。

**保留原始碼**　在自己的電腦操作，只分享示範分頁。請面試官選擇回溯時間，再由你展示結果。單檔版包含前端程式、講稿和報告，請留在自己的裝置。會後如有需要，可提供一張已署名的靜態截圖。水印方便辨認來源，無法阻止錄影。

## Four-minute demonstration

Use the synthetic **Finance mailbox · eight tools** exercise and UTC. All times refer to 1 December 2026 unless stated otherwise.

| Time | On screen | What to explain |
|---|---|---|
| 0:00–0:40 | **Overview → Detection** | MissedSignal replays nine executions across QRadar, Sentinel, Splunk and Elastic. QR-login at 10:05 and AZ-mailbox at 09:45 have late inputs. Both recorded alerts belong to SP-forward. ES-login matches the same event twice in the ten-minute trial. |
| 0:40–1:20 | **Analyses → ExposureLedger**. Filter to **Confirmed** and open receipt E1. | Of 12 messages, M02 and M06 have confirmed external delivery. Only M02 has a trace, T01, matched by ID, time and forwarding action in a separate ClosureLens receipt. E1 is partial. Obtain independent coverage for M06 before signing off. |
| 1:20–1:55 | Return to **ExposureLedger → Check service impact**. | BlockImpact finds 57 historically allowed connections to the same exact domain, two critical endpoints and one exception. Check the service owner, exception and indicator validity before deciding. No block is sent. |
| 1:55–2:25 | **SightImpact → QR-login**. Return and preview **Edit assumptions** with Identity, 90 days and 100% collection. Cancel. | The seven-day proposal saves HK$29.88 a month but loses five asset and detection technique pairs, including two critical pairs. Restoring the original settings removes that modeled loss. A shared ID alone cannot establish the cause of a historical miss. |
| 2:25–2:55 | **QueueTwin → Model recorded alerts**. Preview and cancel. | The supplied scenario has 114 arrivals and 27 unfinished alerts. Of those, 15 are overdue at the cutoff. To model only the two recorded alerts, enter one L1, zero L2, 10 and 5 service minutes, a 20-minute SLA and 30 minutes after the last run. Both alerts still require L2. |
| 2:55–3:20 | **SecondLook**. Compare the before and after choices. | The same observations produced two different decisions in the exercise. One pair cannot establish bias. The cue and responses cannot approve a case or create work. |
| 3:20–4:00 | **ExposureLedger → Prepare handover**. Also select BlockImpact. Preview, then apply. | Confirm S2, Gold, `2026-12-01T21:00:00Z` and a deadline of `2026-12-02T03:00:00Z`. Add a note to check M06 and the service exception. Four failed checks plus two selected follow-ups make six tasks. Gold must acknowledge the shift. Proof must identify the work and be received since the handover. |

![A confirmed external delivery linked to a separate review receipt](samples/workflow/eight-mail.png)

**End with the evidence boundary.** ClosureLens shows the original and current claims, failed checks and outstanding work. A matching delivery trace is a lead. Supply the separate evidence, update the claims and obtain an independent review. Even after the mail follow-up is resolved, a failed policy check can still prevent closure. Use [LAB-003](http://127.0.0.1:8766/workflow?case=03-clear) for the clean closure demonstration.

## 廣東話面試示範

開啟統一總覽，選擇「繁中」。以下時間用 UTC，切換至 HKT 後，畫面時間會加八小時。示範全部用合成資料，毋須 SIEM 帳戶或 AI。

> 今次查一個財務郵箱。兩封郵件有外寄紀錄，但得一封可以同獨立匯入嘅證據配對。我要查清楚另外一封，亦要交代如果即刻封鎖個網域，會影響邊啲服務。

1. **總覽及偵測**　先展示 QRadar、Sentinel、Splunk 和 Elastic 的九次執行。兩次受資料遲到影響，兩個已記錄警報來自 Splunk。用 UTC 示範，10:05 執行時只有 Elastic 搜到 AR-11。把回溯改為十分鐘，Elastic 兩次命中同一次登入。較後收到的 E2 和 E3 亦只計一次登入。
2. **郵件及覆核**　在「專項分析」選 ExposureLedger，篩選「確認送達」。按「查看證據 · E1」核對 M02 的 T01。M06 仍缺乏獨立配對。初次覆核後收到的新證據亦影響兩項陳述。
3. **服務及偵測覆蓋**　BlockImpact 顯示同一網域有 57 次獲准連線、兩個關鍵端點及一項例外。SightImpact 顯示縮短保留期每月只節省港幣 29.88 元，卻失去五組資產與偵測技術的覆蓋。按 QR-login 可核對原規則。
4. **人手及演練**　QueueTwin 的 114 個模擬警報與今次調查實際記錄的兩個警報要分開解讀。SecondLook 用同一組觀察資料比較提示前後的選擇，唔會更改正式結案決定。
5. **交更**　選取 ExposureLedger 及 BlockImpact，加上四項未通過的檢查，預覽應有六項工作。核對期限和負責人後才套用。接更後仍要提交證明，並由另一位覆核人作決定。

**示範收結**　「我會喺交更紀錄寫清楚，邊份紀錄已經核實、邊個要補返證據、幾時到期。就算解決咗外寄跟進，其他未通過嘅檢查仍然要逐項處理。」到「報告」選擇語言、摘要或技術內容。分享前請自行覆核時間及統計數字。

## Exchange files with the standalone tools

| Tool | What the dashboard uses | How to check it |
|---|---|---|
| [MissedSignal](https://github.com/adrianckc/MissedSignal-Public) | Rule inputs and recorded executions | Open the original replay and the selected run. |
| [ClosureLens](https://github.com/adrianckc/ClosureLens-Public) | Independent receipts and analyst claims | Check event time, receipt time, source coverage and cited IDs. |
| [ShiftTrace](https://github.com/adrianckc/ShiftTrace-Public) | Shift history, owners, deadlines and proof | Compare the original shift with the proposed transfer. |
| [ExposureLedger](https://github.com/adrianckc/ExposureLedger-Public) | Messages, rule changes and transport traces | Confirm the exact review mailbox, overlapping period and assessment cutoff. |
| [BlockImpact](https://github.com/adrianckc/BlockImpact-Public) | Historical connections, indicator scope and exceptions | A delivery domain needs its own validity dates and confidence. |
| [SightImpact](https://github.com/adrianckc/SightImpact-Public) | Telemetry source measurements and proposed levels | Follow exact, unambiguous rule IDs into the replay. |
| [QueueTwin](https://github.com/adrianckc/QueueTwin-Public) | A separate roster and alerts or a scenario derived from recorded counts | Check for duplicate counts before accepting service assumptions. |
| [SecondLook](https://github.com/adrianckc/SecondLook-Public) | A standalone exercise or observations from received evidence | The second round reuses the same observations. A changed source requires a new exercise. |

1. In **Reports**, download each primary case and use **Case** in the five analysis rows. Reopen each native JSON in its own app. Use **SOC workflow · Export this stage**. For LAB-008 use `blue-lab` and `finance@blue.example`. Enter `LAB-008` for the parent investigation in each specialist tool. Leave the specialist's own case ID unchanged.
2. In **Import cases → Combine three stages and optional analyses**, supply the three primary stages and select all five specialist stages together. Inspect the preview and apply. A standalone export is a new independent input. A dashboard **Stage** also preserves the link to any original run or receipt selection and table import metadata. Use **Save snapshot** to preserve the change history.
3. To update one analysis in an existing investigation, select **Analyses → Link files**. Use a scoped stage or select one native tool and confirm the active investigation ID. Any open work from a previous version keeps its deadline. Keep earlier snapshots if you need the original data behind that work.

## SIEM exports and local processing

The [format guide](RUNBOOK.md#import-contract) covers QRadar, Microsoft Sentinel, Splunk, Elastic, OpenSearch, Wazuh, Google SecOps, ArcSight, Graylog, Sumo Logic, Generic and Custom. **Import SIEM data** replaces a single table in a linked analysis after preview. Those seven tables are messages, rule changes, delivery traces, connections, source measurements, alerts and training evidence. Import the corresponding case first for its scope and scenario settings. Most exports need field mapping. The Custom profile requires a time mapping. A file with incomplete-search warnings cannot replace an analysis table.

The default path performs no model calls. A configured [local model](RUNBOOK.md#optional-on-device-ai) may highlight a predefined review priority in an executive or full report. A model cannot populate missing evidence, rewrite a report or approve a decision. The app uses local files and an in-memory case. It does not query a SIEM, create live tickets or enforce changes. Acknowledgments are self-declared. Check the original source and authority before relying on them.

Keep JSON files private. Masked reports retain exact times and counts. Review them before sharing. Use only synthetic material in interviews.
