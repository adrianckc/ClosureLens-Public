# ClosureLens · 2.2.1

[繁體中文](README.zh-HK.md) · [Technical guide](docs/TECHNICAL.md) · [All eight tools](https://github.com/adrianckc/SOC-Investigation-Portfolio)

ClosureLens helps SOC analysts review whether late evidence changes a decision to close an alert.<br>
補交的紀錄會改變結案判斷嗎？

**[Try LAB-008 online](https://adrianchoy.xyz/closurelens#try-case)** · [55s demo (MP4)](https://github.com/adrianckc/SOC-Investigation-Portfolio/releases/download/closurelens-demo-v2.2.0-cinetic/ClosureLens_v2.2.0_Cinetic_LinkedIn_55s.mp4)

## Would you close LAB-008?

A forwarded email reached an external address at **09:47 UTC**. The first successful sign-in in the records was at **10:01**. Could that sign-in explain the delivery?

Try this three-minute exercise with synthetic data in your browser. No installation needed.

1. Select **Event time**. Find the forwarding rule change and the first delivery.
2. Switch to **Receipt time**. Do the QRadar and Elastic records describe one sign-in or two?
3. Decide whether to close the case. Which record would you ask for next?

<details>
<summary>Compare your decision with the evidence</summary>

Keep the case open. The rule changed at 09:42, five minutes before delivery. QRadar and Elastic recorded **one** sign-in, 14 minutes after delivery. Check earlier sessions and the audit trail for the rule change before attributing it to anyone.

If you’d reuse this exercise, star the repository to find it again. [Suggest a clearer step](CONTRIBUTING.md) using synthetic examples only.

</details>

[Download interview demo (ZIP)](https://adrianchoy.xyz/assets/ClosureLens-Interview.zip) · [How to open it](#interactive-interview-demo) · [Replay a different case in Python](#reproduce-a-changed-verdict)

**Offline SIEM simulation** · IBM QRadar · Microsoft Sentinel · Splunk · Elastic<br>
Synthetic exports only. No live SIEM connection or model is required.

**[v2.2.1 Stable](https://github.com/adrianckc/ClosureLens-Public/releases/tag/v2.2.1) · source-available under [PolyForm Noncommercial 1.0.0](LICENSE).** Review [changes and upgrade guidance](CHANGELOG.md) before opening earlier cases. Run all commands from the same checkout or extracted release.

## What's new in 2.2.1

This maintenance release hardens the optional local-only synthetic SOC Event Gateway's private files and state directories. It also incorporates the intervening mobile interview navigation, report readability and focus fixes. The separately pinned Review Engine v2.2.0 remains unchanged. [Changes and limitations](CHANGELOG.md).

## 2.2.0 Review UI

The **Review** view makes closure readiness visible before the claims table: failed checks, deferred receipts, decision state and a direct jump to closure checks. Search receipts without changing the investigation. Completeness is not approval. The underlying evidence engine and existing case schema are unchanged apart from the release identifier. [Release validation](docs/UI_REVIEW_CANDIDATE.md).

![Synthetic LAB-008 Review showing four failed checks and Pending decision](docs/review-overview.png)

## Reproduce a changed verdict

Use Python 3.12 or 3.14. From a fresh checkout, run the commands for your OS. The first install needs a package index or a prepared local wheelhouse. No Node build, API key, browser or sibling checkout is required.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py "examples/01 Late evidence.json"
```

**Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py "examples/01 Late evidence.json"
```

Look for **1 supported claim, 1 change, 2 blockers**. A sign-in at 10:01 UTC was only received at 10:08, after the initial review. The zero sign-in count no longer holds. The MFA denial count is unchanged. Check `trace.facts`, `trace.judgments` and `trace.missing` before reading the score. The review remains pending.

[Replay from CSV or JSON](docs/REPLAY.md) · [Engine only](docs/ENGINE.md) · [Troubleshooting](RUNBOOK.md#first-run-checks) · [Changes](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

## Interactive Investigation Graph

**Why was a message delivered 14 minutes before the first observed sign-in?** In synthetic case LAB-008, Splunk records a delivery at 09:47 UTC. QRadar and Elastic record the same sign-in at 10:01. Count it once, inspect the earlier Sentinel forwarding rule and identify the second message that still needs corroboration.

Start the dashboard with `docker compose up --build --wait --wait-timeout 120`.

[Open the local graph](http://127.0.0.1:8766/workflow?case=05-soc&tab=graph) · [90-second walkthrough / 中英文示範](INVESTIGATION_GRAPH.md) · [Eight-tool view](samples/workflow/graph-tools.png) · [Masked report](samples/workflow/eight-en.pdf)

![Graph with four synthetic SIEM receipts, three distinct events and two sign-in receipts](samples/workflow/graph-en.png)

Switch between **Evidence** and **Tools** to trace the receipts, inspect the replay or open any of the eight tools. Solid lines show matching records or recorded tasks. Dashed lines show context, simulations or training. Time order alone cannot establish cause. The graph cannot approve closure or change a SIEM.

## Can we still close the case after new evidence arrives?

Open [ClosureLens](http://127.0.0.1:8766) and select **01 Late evidence**. Open the [combined dashboard](http://127.0.0.1:8766/workflow) or the [guided interview](http://127.0.0.1:8766/workflow/interview). All eight engines run in this process. The other seven servers can stay stopped.

Compare the 10:06 UTC review with the 10:08 receipt. EV-01 is a sign-in at 10:01. Trace the changed claim back to the evidence ID and check which questions still need an owner.

**Expected result**

One of two claims is supported, one changes and two blockers remain. A human reviewer makes the final decision.

[Run the tests and check both report languages](docs/TECHNICAL.md#verification) · [View the example](examples/01%20Late%20evidence.json)

By [Adrian Choy (@adrianckc)](https://github.com/adrianckc) · [PolyForm Noncommercial 1.0.0](LICENSE) · [Required notice](NOTICE) · [Third-party terms](THIRD_PARTY_NOTICES.md)<br>
For commercial use, contact the author separately. 商業用途請先與作者另議。

---

Review structured SOC claims against evidence available at two points in time. Inspect citations, coverage gaps and contradictions before a human makes the closure decision.

## Interactive interview demo

**Two messages left a finance mailbox. Why is the case still open?** Walk through one synthetic investigation across all eight tools. Change the detection window, challenge a claim, test a staffing decision and hand the evidence gap to the next shift.

- **Without a server** — [Download the interview demo (ZIP)](https://adrianchoy.xyz/assets/ClosureLens-Interview.zip). Unzip and open the HTML in a desktop browser. All eight steps, presenter notes and masked HTML reports are inside.
- **HTML file only** — On the [GitHub source page](samples/workflow/ClosureLens-Interview.html), choose **Download raw file** on desktop or **⋯ → Download** in the file toolbar on mobile.
- **With the dashboard** — Choose **Interview demo** in [the workspace](http://127.0.0.1:8766/workflow) or [open the demo directly](http://127.0.0.1:8766/workflow/interview). The new tab starts from LAB-008 regardless of your active case. Use **Inspect original** to examine the corresponding dashboard stage in another tab.

Use **← / →** to move, **N** for presenter notes and **End** for the wrap-up. The four-minute countdown is optional. [Printable cue sheets · English and 香港繁體中文](samples/workflow/Interview-Cues.pdf) · [Walkthrough and scope](EIGHT_TOOLS.md#interactive-interview-mode)

**香港繁體中文**　[下載離線面試示範（ZIP）](https://adrianchoy.xyz/assets/ClosureLens-Interview.zip)，解壓後在電腦瀏覽器開啟 HTML，再按「繁中」。如要直接下載 [HTML 原始碼](samples/workflow/ClosureLens-Interview.html)，電腦選 **Download raw file**，手機在檔案工具列選 **⋯ → Download**。亦可以在統一總覽按「面試示範」，用獨立分頁演練，不會改動手上的調查。按 **N** 查看廣東話講稿和面試追問。所有演練都用合成資料，毋須連接 SIEM 或啟用 AI。

**Try the same sign-in in two systems.** Switch from QRadar to Elastic and change the lookback from 5 to 10 minutes. Elastic matches AR-11 twice, but it is still one sign-in with zero recorded alerts. Compare Sentinel and Splunk, then return to Elastic and open **ClosureLens → Later cutoff** to reconcile E2 and E3.

**現場示範**　先選 QRadar，再選 Elastic，把回溯由 5 分鐘改到 10 分鐘。同一次登入在 Elastic 命中兩次，已記錄警報仍是零。進入 ClosureLens，按「較後截止時間」，查看兩份證據如何核實同一次登入。

![QRadar, Sentinel, Splunk and Elastic on the same case. Elastic shows two hits, one unique event and no recorded alerts.](samples/workflow/interview.png)

## Eight-tool SOC investigation workflow

**Optional event-driven lab:** [SOC Event Gateway v1.0.0](https://github.com/adrianckc/ClosureLens-Public/blob/soc-events-v1.0.0/soc_events/README.md) accepts signed, fixed synthetic events for the pinned standalone ClosureLens Review Engine engine via a shared local-only HTTP gateway, with persistent deduplication, bounded queue/retries and human review. It is a separate optional capability, not a live integration or operational approval; existing app/CLI/MCP behavior remains unchanged.

**Optional AI-agent integration:** [SOC MCP Hub v1.0.0 setup](https://github.com/adrianckc/ClosureLens-Public/blob/soc-mcp-v1.0.0/soc_mcp/README.md) provides eight read-only tools for pinned standalone ExposureLedger, BlockImpact, SightImpact and QueueTwin synthetic demonstrations via local stdio. This separate capability does not change the application, connect to live systems or authorize operational actions.

Start **ClosureLens** and open [the unified dashboard](http://127.0.0.1:8766/workflow). The synthetic finance-mailbox case opens with two external deliveries. Only one trace matches a separate review receipt. Follow that discrepancy from a detection replay through service-impact checks, evidence review and shift ownership. One local process runs all eight engines. No SIEM account or model is required.

[Four-minute interview demo](EIGHT_TOOLS.md) · [Setup](RUNBOOK.md) · [Workflow](WORKFLOW.md) · [API and source checks](INTEGRATION.md) · [Mailbox](samples/workflow/eight-mail.png) · [Mobile](samples/workflow/eight-mobile.png) · [Queue](samples/workflow/queue.png)

![LAB-008 timeline and case-specific results from all eight tools](samples/workflow/eight-overview.png)

**香港繁體中文**　啟動 ClosureLens 後，開啟 [統一調查總覽](http://127.0.0.1:8766/workflow)，按「繁中」並切換至 HKT。預設個案 LAB-008 已連結八個工具。從「專項分析」查核兩封外寄郵件，返回覆核證據，再試算服務影響、偵測覆蓋和人手。交更前可預覽工作和期限。SecondLook 演練與正式決定分開。另有[五個合成快照](workflow_samples)可供匯入。

**LAB-008 reports**　[English PDF](samples/workflow/eight-en.pdf) · [English HTML](samples/workflow/eight-en.html) · [香港繁體中文 PDF](samples/workflow/eight-zh-HK.pdf) · [香港繁體中文 HTML](samples/workflow/eight-zh-HK.html)

## Standalone investigation review

[Three-minute walkthrough](INTERVIEW.md) · [Earlier offline portfolio snapshot](samples/SOC-Portfolio-v1.0.zip) · [Local setup](RUNBOOK.md)

**面試示範**　解壓整個 [離線示範包](samples/SOC-Portfolio-v1.0.zip)，開啟 `index.html`，對照「10:06 初審」與「10:08 補證」。選擇 ShiftTrace 的「接收覆核」，查看下一更需要核實的三項工作。所有示範均使用預先計算的合成資料，毋須登入或啟用 AI。

![Synthetic investigation](preview.png)

**Could an apparently sound closure become unsafe two minutes later?** Replay case LAB-001 at 10:06 UTC. The exports support both zero-count claims. Include later evidence and inspect the authentication rail. The 10:08 follow-up introduces EV-01, a successful sign-in at 10:01. The claim changes, even though the original evidence asserted complete coverage.

[English PDF](samples/ClosureLens-en.pdf) · [繁體中文 PDF](samples/ClosureLens-zh-HK.pdf) · [English HTML](samples/ClosureLens-en.html) · [繁體中文 HTML](samples/ClosureLens-zh-HK.html) · [Import, API and local setup](RUNBOOK.md)

在 **證據** 頁重播初審，再加入後補紀錄。完整度由 100 分降至 75 分。切換至 **對照案例**，設定調查員及另一位覆核人，再記錄決定。修改證據後，舊有決定會標示為需要重新覆核。系統不會代你關閉工單。

## Investigation quality controls

If `review.holds` shows a pending receipt or gap confirmation, advance the cutoff and inspect the evidence before recording approval. A historical snapshot may have zero blockers while later evidence is still waiting. Use **Evidence trail** to distinguish missing source coverage from missing coverage in a particular claim's citations.

- All seven gates must pass for approval. Completeness weights supported claims (30), fully covered sources (30), valid citation sets (20) and required checks present (20). An unresolved follow-up, a positive policy indicator or an unsupported draft statement can still block a 100-point case.
- **Record an independent review** after setting an investigator. Return the case for evidence, escalate it or record approval by a different named reviewer. Save the case JSON to retain the rationale. Edits invalidate the old decision. Snapshot and previous-entry hashes check local consistency. Names are self-declared and the record is unsigned. The application cannot authenticate reviewers or detect a rewritten history.
- **Team quality review** counts each case once and groups unmet gates. It rejects duplicate case IDs. Upload separate scoped cases or use the six examples. Use the aggregate export to identify evidence and training needs.
- Export the masked **Team report** in the current workspace language. It includes review status, stale decisions, changed claims, recurring gates and their denominators, with case aliases in input order. Five of six examples have blockers. One has a changed verdict. See the [English team PDF](samples/ClosureLens-team-en.pdf) and [繁體中文團隊報告](samples/ClosureLens-team-zh-HK.pdf). The API accepts `cases` and report `options` at `POST /team/reports/html` or `/team/reports/pdf`. Small groups and case order can still reveal identity.
- Use `GET /policies` to inspect twelve local policies and supported actions. The initial three are described below. Others cover inbox rules, privilege changes, endpoint alerts, data transfer, token abuse, remote access, malicious links, cloud changes and MFA fatigue. These are illustrative minimum checks.
- To verify a draft, supply `"statements":[{"claim_id":"C0","count":0,"origin":"model"}]`. Counts from analyst and model drafts are checked against linked claims, scope and evidence. Extract and review the statements yourself. The engine cannot interpret arbitrary prose.

## MissedSignal integration

Use **Link paired sample** or attach the raw findings JSON from [MissedSignal](https://github.com/adrianckc/MissedSignal-Public). Primary and related runs retain their profile and outcome. A late event can be linked by ID and exact timestamp if the import audit reports no generated IDs. Correlations need independent confirmation of source, tenant, subject and provenance. The attachment never supplies case evidence. MissedSignal uses `(start, end]` for query time. ClosureLens uses `[start, end)` for evidence time.

Add an independently verified gap to `confirmed_gaps` only after checking the underlying source. A late query or failed rule is insufficient. Intersecting intervals are clipped and merged when confirmation becomes available. The references are analyst attestations. This example is a separate hypothetical finding.

```json
{"schema_version":"1.0","finding_id":"F1","case_id":"LAB-001","type":"telemetry_gap","source":"mfa","start":"2026-12-01T10:01:00Z","end":"2026-12-01T10:03:00Z","confirmed_at":"2026-12-01T10:12:00Z","status":"confirmed","evidence_refs":["collection-audit-7"]}
```

**SIEM import** appends one evidence record. Map the ID, timestamp and normalized action. Set a unique evidence ID, source, interval, receipt and status. The optional `actions` dictionary maps exact exported values to the policy vocabulary. A partial result warning forces truncated coverage. The importer never assumes a new export is complete by default.

**Ambiguous references** appear separately when the same event ID and time occur on different sources. Copies on the same source may point to multiple evidence files and still count once. A missing generated-ID count prevents linking. An invalid count is rejected.

### Follow the case into the next shift

To compare [MissedSignal](https://github.com/adrianckc/MissedSignal-Public) and ClosureLens alone, place the two trusted checkouts side by side with the default `-Public` suffix and run `python check_pair.py`.

For the browser handover through [ShiftTrace](https://github.com/adrianckc/ShiftTrace-Public), the verifier compares selected source files in all seven sibling checkouts first. Follow the [integration setup](INTEGRATION.md#engine-provenance-and-checks) using only ClosureLens's Python dependencies. The other projects pin a different FastAPI version. Run `python handover.py` here to transfer synthetic findings through three local workspaces with AI off. The test stops its temporary servers on exit.

In ShiftTrace, **Review intake** accepts the ClosureLens findings for LAB-001 after the synthetic tenant has been confirmed. The three unmet checks become unacknowledged work. Two closure blockers can affect three different checks. Neither handoff closes a ticket. [See the guided interview route](INTERVIEW.md).

## Try the lab

The React build is included. Use Python 3.12+ (tested locally on Windows with Python 3.14). Only dependency installation requires a package registry. On an already prepared Windows machine double-click **Start.cmd**, then open [the local console](http://127.0.0.1:8766). Press Ctrl+C to stop.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python app.py
```

On Linux replace the interpreter path with `.venv/bin/python`. For the following commands use the interpreter with the requirements installed.

```sh
python app.py "examples/01 Late evidence.json"
python -W error -m unittest -v
```

The CLI writes a JSON report to stdout. The UI holds edits in memory and resets on refresh or scenario change. Save a **case** for replay and **findings** for review. The digest covers the sorted, JSON-serialized input, not the original export bytes or chain of custody.

## Five-minute walkthrough

1. Open **Late evidence** and choose **Replay original review**. At 10:06 the submitted exports support both negative claims.
2. Select **Include later evidence**. A later record received at 10:08 contradicts C0. Inspect EV-01 even though the analyst never cited it.
3. Attach MissedSignal's **Late arrival** findings for LAB-001. The tool lists the replay findings separately. A missed alert is insufficient to infer that a log source was unavailable. With both project folders side by side, run `python check_pair.py` for an executable integration check.
4. Compare partial coverage, missing citation and control cases. Change a complete export to truncated in the JSON editor and rerun.

## Review contract

Use a separate case for each subject and tenant. The importer assumes records have already been scoped to that subject. Keep all clock offsets in the input. Evidence applies to [start, end). Each entry must include a unique ID, source, covered interval, received time, query status and events. Use complete only after verifying coverage, permissions and pagination. Other statuses are partial, failed, unavailable and truncated.

- The original snapshot uses evidence received by reviewed. Reassessment uses evidence received by as_of. Both evaluate the same claims. Save a new version of the case to preserve history.
- Only complete intervals contribute to coverage. Even partial evidence can disprove an exact count. Zero matching records with missing coverage cannot support a negative claim.
- Matching events deduplicate by source and event ID. Conflicting copies are rejected. All relevant records are considered for contradictions. Citations must independently cover the interval and observed events.
- Claims are structured exact counts. Normalize action values before review. Unknown actions fail closed. See `GET /policies` for the full vocabulary, including authentication (success, failure), mfa (approved, denied, timeout), lockout (locked, unlocked), mail (delivered, blocked, quarantined, forwarded) and web (clicked, blocked).
- Minimum checks include suspicious-login (authentication success, MFA denied), brute-force (authentication success, lockout locked) and phishing (mail delivered, web clicked). A positive required indicator prompts manual review even when correctly reported. Add unresolved issues in `unresolved` and extra required source/action pairs in `additional_checks`. These cannot remove the built-in checks.
- These small demonstration policies do not establish a benign outcome, MFA completion, compromise or exfiltration. A ready result only indicates readiness for human review under the selected checks. The tool cannot close tickets, parse free-text notes or verify the truth of supplied coverage metadata.
- Attached MissedSignal findings must match case ID and version. Verify their provenance independently before relying on them.

Background: [Microsoft Entra authentication detail limitations](https://learn.microsoft.com/en-us/azure/active-directory/authentication/howto-mfa-reporting).

## Local AI is optional

With no model configured, both the CLI and dashboard operate without an AI service. To enable optional follow-up questions, first start an existing local [Ollama](https://docs.ollama.com/api/openai-chat-completions) service with an installed chat model, then run in a new PowerShell session:

```powershell
$env:SOC_LOCAL_MODEL = 'qwen3:1.7b'
$env:SOC_LOCAL_PORT = '11434'
python app.py
```

For another local service change the model and port. It must accept unauthenticated non-streaming POST requests at `http://127.0.0.1:PORT/v1/chat/completions`. Use a locally hosted model and verify the service's own routing and logging. An explicit button press sends only fixed metric names, counts and outcome codes. No raw evidence or identifiers are included. The answer can be wrong and never changes the report. Clear the environment variables and restart to disable.

## Development

- `closurelens_review/` contains the data model and deterministic analysis. `engine.py` and `quality.py` preserve the host imports. `app.py` exposes CLI and loopback API. `ui.tsx` and `view.tsx` render the dashboard.
- GET /schema returns the case schema. POST /analyze accepts a case JSON object (under 4 MB). Include the header `X-Local-Review: 1`. POST /explain is optional. Keep this single-user lab on loopback. No authentication, persistence or network deployment hardening is provided.
- [Run the release checks](RUNBOOK.md#checks). With the MissedSignal checkout alongside this project, `python check_pair.py` also verifies both CLIs and multi-rule linkage.
- Keep case files and reports outside version control. Use synthetic examples for public demonstrations. Exports can expose identifiers. Review each file before publication.
