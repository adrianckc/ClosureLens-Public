# Why a case can change after review

**Interview opener.** A successful sign-in was absent from the alert queue. The first exports looked complete. Can we show when the evidence changed, which claim needs correction and who still needs to act?

**廣東話開場。** 一宗成功登入冇出告警，初審嘅兩份匯出紀錄又顯示資料完整。之後多咗一份證據，點樣知道邊句結案陳述要改，同埋下一更要跟進啲乜？

## Choose a live demonstration

For all eight projects, start the [guided four-minute demo](EIGHT_TOOLS.md#interactive-interview-mode) in the dashboard or open the downloaded [single-file edition](samples/workflow/ClosureLens-Interview.html). Take the [English and Cantonese prompts](samples/workflow/Interview-Cues.pdf) to the interview. The shorter sign-in exercise below uses the original three-stage case.

Open [LAB-001](http://127.0.0.1:8766/workflow?case=01-late) after [local setup](RUNBOOK.md). Use the built-in synthetic data and UTC. The live workflow and the precomputed interview archive are separate demonstrations.

1. **First minute.** Select the 10:05 MissedSignal execution. The 10:01 event became searchable at 10:08. At 10:10 a five-minute window misses it. The ten-minute trial matches, while actual alert counts remain zero.
2. **Second minute.** Select E2 on the ClosureLens lane and open Review. The count changed from zero to one. Cite E0 and E2 and correct C0 to one. Completeness reaches 100, yet an observed policy event still blocks approval. Show the disabled approval option and explain when to escalate.
3. **Third minute.** Choose **Prepare handover**. Set S2, Gold, `2026-12-01T13:00:00Z`, deadline `2026-12-01T19:00:00Z`, and a short note. Verify scope. Preview the one remaining task, apply, then accept as Gold. Open Queue and load the five snapshots. The separate lost-context case has two overdue tasks despite a 100-point review.

**廣東話講法**　「我可以用重播解釋點解五分鐘嘅規則睇唔到呢次登入。至於登入有冇發生，就要睇獨立匯入嘅證據。修正陳述之後，完整度可以去到一百分，但個案仲有需要調查嘅登入事件，所以我會保留跟進工作，交畀下一更確認。」

For a clean close and a later reassessment, use [Ready for review](WORKFLOW.md#close-and-reassess). The local decision log uses self-declared names. These exercises measure behavior on synthetic inputs.

## Earlier offline portfolio archive

Download the [eight-project interview kit](samples/SOC-Portfolio-v1.0.zip), extract the whole archive and open `index.html`. Select **English** or **繁體中文**. The walkthrough uses precomputed synthetic cases and actual workspace screenshots. It runs without Python, a model or network access. Use the live walkthrough below to process new inputs and exchange files.

1. Start on **ClosureLens**. Open the 10:06 review report, select **10:08 evidence** and compare the new report. The record arrives at 10:08 UTC. The reassessment uses a 10:15 cutoff. The full application exports the current cutoff even when viewing history. The kit preserves a separate report generated with the earlier cutoff.
2. Choose **ShiftTrace → Intake**. Three review tasks need acknowledgment. First shift and Fourth shift use a separate exercise. Select **MissedSignal → Full replay** to demonstrate the 120 versus 121 second boundary.
3. Open **Speaking notes** for the three-minute script, role-specific scenarios and six follow-up questions. The `guides/` directory contains printable HTML and PDFs in both languages. The `reports/` directory contains 13 sets of masked reports in UTC. The standalone repository samples use HKT. Match aliases by evidence, time and counts.

**香港繁體中文**　解壓後開啟 `index.html`，按「面試講稿」即可查看三分鐘示範及追問。10:08 是收到證據的時間，10:15 才是再次覆核的截點。「第一更」和「第四更」屬另一個情境。如瀏覽器停用 JavaScript，可直接開啟 `guides/` 及 `reports/` 內的 PDF。

Run `python portfolio.py` from a trusted checkout to verify the ZIP and both internal manifests with the standard library. The [browser check](smoke.py) opens a freshly extracted copy offline, visits all 17 views in both languages and compares the displayed ClosureLens results against the engine. The kit is a v1.0 snapshot. A checksum alone cannot authenticate the publisher.

## Three-minute walkthrough

Use synthetic LAB-001 only. All times below are UTC. The services use separate loopback ports 8765, 8766 and 8767. The workspaces run with local AI off.

| Time | Show | Explain |
|---|---|---|
| 0:00–0:40 | In [MissedSignal](https://github.com/adrianckc/MissedSignal-Public) open **01 Late arrival** and export findings. | EV-01 occurred at 10:01 and became searchable at 10:08. A five-minute query at 10:10 already excludes it. A ten-minute replay changes a modeled match. It cannot rewrite the previously recorded alerts. |
| 0:40–1:20 | In ClosureLens choose **Replay original review**, then **Include later evidence**. | The 10:06 evidence supports both negative statements. The export received at 10:08 contradicts C0. Completeness falls from 100 to 75. Ask the interviewer why a complete interval can still contain a false assertion. |
| 1:20–1:50 | Attach the findings under **MissedSignal handoff**. | ID and time link EV-01 to E2. Its evidentiary value comes from E2. The detection handoff is a lead. Confirm scope independently. A collision across two sources is flagged and left unlinked. |
| 1:50–2:20 | Check the seven gates. Export findings. | The incorrect statement and the observed sign-in produce two blockers. Three quality checks fail, including citation integrity. Neither a score nor a model recommendation can authorize closure. |
| 2:20–3:00 | In [ShiftTrace](https://github.com/adrianckc/ShiftTrace-Public) select **04 Review intake**. Verify the synthetic tenant, set `2026-12-03T08:00:00Z` and import the ClosureLens results. | Preview the three commitments before applying. Download the handover draft. The receiving owner must confirm it. Historical notes remain unchanged. |

Run `python handover.py` to exercise the same file exchange. The test launches the local code from sibling checkouts, so use trusted copies. If only this repository is available, **Link paired sample** uses the checked-in synthetic MissedSignal result. [The team briefing](samples/ClosureLens-team-en.pdf) provides a separate management discussion.

## Questions worth rehearsing

**Why did the first review pass?** The reviewer had a scoped complete export and a valid citation at that cutoff. A later result contradicted the count. The next step is to verify search visibility, ingestion, query, permissions, time conversion and pagination. None of these causes can be established from a zero count alone.

**What if the reviewer edits evidence after approving?** The decision becomes stale when the reviewed input changes. Each record includes its predecessor digest. Names and history are self-declared. A deployed workflow would need authenticated identity, durable controlled storage and independent audit.

**Why are there more failed checks than blockers?** One contradicted claim can also lack a valid citation. Five of six synthetic cases have a claim-support failure, or 83.3% of this batch. This is a deliberately constructed training set. It cannot estimate a real team's error rate.

**點樣講 AI 嘅角色？** 判斷由明確規則計算。未開 AI 都可以完成分析、覆核及匯出。啟用後只會按要求交出固定欄位同統計數字，模型可以建議優先覆核項目。未知代碼會被拒絕。模型唔可以加證據、批核或更改工單。

## Pick a follow-up by interview role

| Interview topic | Demonstration |
|---|---|
| Email incident response | [ExposureLedger](https://github.com/adrianckc/ExposureLedger-Public) compares a forwarding condition, a confirmed delivery and an incomplete trace. |
| Detection engineering | [SightImpact](https://github.com/adrianckc/SightImpact-Public) preserves critical asset coverage while comparing retention and sampling costs. |
| SOC operations | [QueueTwin](https://github.com/adrianckc/QueueTwin-Public) separates completed breaches, overdue work and pending alerts. |
| Coaching | [SecondLook](https://github.com/adrianckc/SecondLook-Public) records a decision before revealing a contextual cue. |
| Change review | [BlockImpact](https://github.com/adrianckc/BlockImpact-Public) compares observed IP and domain impact with active exceptions. |

Keep real cases, analyst details, customer names and internal queries out of interviews. The portfolio uses synthetic examples, local exports and modeled behaviors. Vendor connections, external ticket updates and live controls are outside its scope.
