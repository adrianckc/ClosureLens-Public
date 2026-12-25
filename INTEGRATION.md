# Integration and verification

The [SOC investigation workflow](WORKFLOW.md) runs inside the ClosureLens FastAPI process. `/` still serves the individual review screen. `/workflow` serves the combined React app. Browser requests stay on the same origin. The workflow calls local Python engines directly and can run with the other seven servers stopped. The [eight-tool guide](EIGHT_TOOLS.md) follows one case across all eight engines.

```mermaid
flowchart LR
    A[Scoped files or SIEM export] --> B[MissedSignal replay]
    B -->|Execution context| C[ClosureLens review]
    D[Separate evidence receipts] --> C
    C -->|Proposed unmet checks| E[Human confirmation]
    E --> F[ShiftTrace commitments]
    F -->|Owner and supporting proof| G[Independent review and local closure]
    C --> G
    H[New evidence or changed inputs] --> C
    I[ExposureLedger] -->|Delivery review and proof requirement| C
    I -->|Analyst confirms domain| J[BlockImpact]
    J -->|Optional task| E
    B -->|Recorded alert counts| K[QueueTwin]
    K -->|Optional task| E
    L[SightImpact] -->|Match exact rule ID| B
    L -->|Optional task| E
    D -->|Received observations only| M[SecondLook practice]
```

## Stage exchange

The [MissedSignal](https://github.com/adrianckc/MissedSignal-Public), [ClosureLens](https://github.com/adrianckc/ClosureLens-Public) and [ShiftTrace](https://github.com/adrianckc/ShiftTrace-Public) standalone screens offer **SOC workflow · Export this stage**. Each application checks its native case and returns a `soc-stage/v1` packet. To demonstrate the complete transfer, use **01 Late arrival**, **01 Late evidence**, **04 Review intake**, tenant `blue-lab` and subject `demo@example.invalid`. Choose **Import cases → Combine three stages and optional analyses** in the dashboard.

| File or endpoint | Contents and checks |
|---|---|
| `POST /workflow/stage` in a primary app | Send `document` as the original UTF-8 JSON string, plus `tenant`, `subject` and boolean `confirmed`. The response contains `format`, `tool`, `case_id`, `tenant`, `subject`, `case` and `sha256`. |
| `soc-workflow/v1` | Holds `workspace` (tenant, detection, review and shift inputs), `history` and `sha256`. Event IDs remain strings or native integers in the input file. Keep the document opaque in JavaScript. |
| `soc-study/v1` | One of the five specialist apps accepts the same stage request plus `investigation_id`. Keeps its native `case_id` and binds the parent investigation, tenant, subject and named tool. ExposureLedger requires the subject to equal the mailbox. |
| `soc-workflow/v2` | The workspace adds a nonempty `studies` map. Each entry contains a scoped packet, an input origin and optional import audits or a derivation digest. Adding a first analysis upgrades a v1 snapshot while preserving prior history. |
| `/workflow/export/detection` | MissedSignal case with the original rule history and current replay inputs. |
| `/workflow/export/review` | ClosureLens case with recomputed MissedSignal context and any ExposureLedger assessment. Combining this with different detection inputs or missing mail context fails until the discrepancy is reconciled. |
| `/workflow/export/shift` | ShiftTrace case with commitments, evidence and shifts. |
| `/workflow/export/replay`, `/workflow/export/findings`, `/workflow/export/draft` | Raw replay results, review findings and the unacknowledged handover summary. Use the corresponding **case** export to reopen a standalone input. |

A packet's SHA-256 digest covers every property except `sha256`. Canonical JSON uses sorted keys, ASCII escapes, no extra whitespace and no non-finite numbers. Snapshots hash the workspace before and after each step. No-op edits, broken history links and an unexpected revision are rejected. A revision compares the two client-supplied values in a single request. There is no shared lock or authoritative server history. Unsigned hashes detect accidental edits only. A person with write access can reconstruct the file and its checksums.

## API

POST requests use `Content-Type: application/json` and `X-Local-Review: 1`. Browser origin and host must match. Keep the complete HTTP body below 4,000,000 bytes. A packed file reserves space for JSON escaping and option fields. The escaped snapshot may occupy up to 3,750,000 bytes. A large case might still need smaller batches of new evidence. Limits include 500 steps, 12 rules and 250,000 event/run pairs per investigation. Review evidence, rule inputs and shift history have their own engine limits.

| Route under `/workflow` | Request |
|---|---|
| `GET /config`, `GET /examples/{key}` | Inspect available profiles, policies and samples. Load a sample such as `01-late`. |
| `POST /begin` | Detection JSON string, confirmed scope, investigator, policy, per-source analyst counts, interval, review and cutoff times, severity and owner. No evidence or acknowledgment is invented. |
| `POST /start` | `tenant`, `subject`, `confirmed` and the three JSON strings `detection`, `review`, `shift`. Primary files can be scoped packets or native cases. Optional `studies` is an array of up to five scoped JSON strings. A bad scope, duplicate tool or mismatched embedded context rejects the entire request. |
| `POST /open` | `document` string. Recompute from the saved inputs and validate history. |
| `POST /preview` | `document`, `revision` and a typed `change`. The response includes `base`, the proposed `document`, `revision`, `history` and recalculated `view`. Retain it explicitly or discard it. |
| `POST /export/{kind}` | `document` and `revision`. Select an export from the table above. |
| `POST /analyses/{tool}/{kind}` | Send `document` and `revision` and select `case`, `stage` or `findings`. The dashboard stage retains any derived-input metadata or table audits. Raw cases are portable standalone inputs. |
| `POST /reports/{html,pdf}` | `document`, `revision` and `options` with `language`, `audience`, `zone`, `masked: true` and optional `local_ai`. |
| `POST /queue`, `POST /queue/reports/{html,pdf}` | `documents` is an array of 1–20 snapshot strings. Reports also require `options`. The server recomputes all metrics from each snapshot. |

This read-only example runs against a local service, discards the proposed change, and sends no requests to AI or a SIEM.

```python
import httpx

with httpx.Client(base_url="http://127.0.0.1:8766/workflow/",
                  headers={"X-Local-Review": "1"}, trust_env=False) as client:
    before = client.get("examples/01-late").raise_for_status().json()
    data = {k: before[k] for k in ("document", "revision")}
    data["change"] = {"kind": "trial", "rule": 0, "minutes": 15}
    proposal = client.post("preview", json=data).raise_for_status().json()
    assert proposal["base"] == before["revision"]
    assert proposal["revision"] != before["revision"]
    print(proposal["view"]["rules"][0]["comparison"])
```

### Transition rules

The [typed actions](workflow/actions.py) cover `trial`, `events`, `evidence`, `claim`, `reviewer`, `decision`, `handover`, `acknowledge`, `resolve`, `clock` and `close`. Rule indexes start at zero. Trial inputs and separate evidence receipts trigger fresh analysis. A returned or escalated case stays visible. An approval needs current evidence, no failed check or hold, and a different named reviewer. A later shift after an approval requires renewed review unless the closing shift cites that approval. A later scoped receipt must be considered before approval.

A transfer carries all open work, including omitted tasks. Matching active review tasks keep their original identifiers, evidence and deadlines. When an identical finding recurs after a verified resolution, the new proposal includes the previous resolved IDs and receiving shift in its origin digest. The earlier work remains in the native history. A task can be resolved only by the acknowledged owner with a reason and proof linked to that task. A failed check must be reconciled first. The local closing shift records its approval receipt separately from investigative evidence.

The [analysis actions](workflow/study_actions.py) require explicit confirmation. `attach` consumes a set of scoped files or one named native case. `import_rows` replaces a single table, keeping the profile, row count, field mapping and file hash. `plan` changes the selected model assumptions. `capacity` derives a scenario from recorded runs. `practice` derives neutral observations from available evidence. `respond` records each of two practice responses. A changed source digest marks derived work stale and blocks dependent actions until it is rebuilt. The API returns a preview. Keep the new document only after human review.

A `handover` may name specialist tools in `studies`. Each selected version opens a concern tied to the scoped input digest. The next owner can resolve it only with linked proof received since transfer. A prior open concern survives a later input replacement. A previous version's proof does not discharge the new version. Training never opens work. Follow-up enforcement in this file is local. Names and checksums do not establish a user's identity.

The queue sorts by overdue work, omitted work, stale decisions, escalations, acknowledgment, returned cases, mailbox holds, outstanding evidence, other shift issues, assigned work, independent review, approval and completed cases. Ties use the severity floor, earliest outstanding deadline and case ID. The order is a review aid. It has no live clock or SLA authority. Profiles count each case once per associated profile and can overlap.

### Interview boundary

The [interview page](http://127.0.0.1:8766/workflow/interview) has its own document and tab. The dashboard link sends `lang` and `zone`. The reverse **Inspect original** link opens `case=05-soc` and selects a known tool and profile in a separate tab. Neither direction transfers a case, edit or queue. The ordinary workflow API still accepts files through the existing import path.

| Method | Path | Contract |
|---|---|---|
| GET | `/workflow/interview/story` | Returns `story` and the `ai` availability flag. No client-supplied snapshot, prompt or answer. |
| GET | `/workflow/interview/download` | Downloads the [single-file build](samples/workflow/ClosureLens-Interview.html) containing the projections and offline reports. |
| POST | `/workflow/interview/reports/{kind}` | `html` or `pdf`, using the same origin, JSON and `X-Local-Review: 1` requirements as the rest of the app. Accepts only a fixed stage plus masked, full report options. |

```json
{"stage":"both-proof","options":{"language":"zh-HK","zone":"HKT","masked":true,"local_ai":false}}
```

`base` is the original case. Combine `mail-` or `both-` with `sent`, `accepted` or `proof` to reproduce a specific handover. The mail follow-up is always included. The second branch adds the service check. [The projection](workflow/interview.py) verifies the bundled snapshot checksum and a pinned revision before running the same analysis, transfer, acknowledgment and resolution logic as the workspace. Cached views are synthetic only. The browser selects an already-computed outcome. There is no write to the active workflow.

The four case histories in [LAB-008](workflow_samples/05-soc.json) contain nine executions across QRadar, Sentinel, Splunk and Elastic. The Elastic search result uses `hits.hits[]._source`, with [`@timestamp` for occurrence](https://www.elastic.co/docs/reference/ecs/ecs-base) and [`event.ingested` for arrival](https://www.elastic.co/docs/reference/ecs/ecs-event). An explicit lab field, `available`, supplies the separate search visibility time. The replay uses `event.id` to match the original sign-in across exports. It never treats Elasticsearch's document `_id` as the shared event identifier.

The rule-to-receipt join checks profile, event ID and UTC instant. E2 and E3 both cite AR-11, so the reviewer sees two receipts and one sign-in. The separate 12-format comparison holds the QR-login clocks, search visibility and run history fixed across parsers. Neither exercise connects to a live SIEM.

Capacity and retention changes are independent exercises. The nine choice pairs use the existing SecondLook engine with fixed observations. None of these alternatives changes the training record, report inputs or number of recorded alerts.

The [portable builder](interview.py) creates seven stages in two languages and two time zones. Its HTML contains an embedded data block, hash-specific script and style permissions, and no network dependency. The exported reports have their own print styles and no executable scripts. Local AI is unavailable offline. [API checks](test_interview.py) compare all 28 variants with the hosted renderer. The [browser exercise](interview_smoke.py) opens the downloaded file with networking disabled and verifies both branches, navigation, language, timings and downloads.

### Engine provenance and checks

[Public revisions](docs/SOURCES.md) and [source pins](workflow/upstream/sources.json) identify the exact MissedSignal replay, diagnostics, adapter and Sigma reader and the ShiftTrace engine, scope and transfer modules. They also cover the five analysis engines, their scope validators and the SecondLook response handler. Only imports within each copied package are made relative. The dashboard uses the local ClosureLens review logic and the shared format contract. No uploaded Python modules are loaded. Upstream edits do not silently change the embedded engines. Verify a new pin against the intended sibling revision, and review the updated source and manifest together.

```sh
python verify_engines.py
python -m unittest -v
npm ci --ignore-scripts
npm run build
python interview.py check
python smoke.py
```

The dashboard and browser suite run from ClosureLens alone. For the optional comparisons below, place trusted copies of the [seven pinned revisions](docs/SOURCES.md) beside `ClosureLens-Public` with their default names ending in `-Public`. Verify the revisions yourself before running them. Both browser comparisons check selected source files across the seven siblings. The file check does not verify Git HEAD, server entry points or browser bundles.

Use one fresh ClosureLens environment with `python -m pip install -r requirements.txt -r requirements-pdf.txt` and follow the [browser setup](RUNBOOK.md#outputs). These scripts launch the other tools with the same interpreter. Installing the siblings' requirements in this environment would introduce conflicting FastAPI pins. Run the following from `ClosureLens-Public`.

```sh
python verify_engines.py --siblings
python check_pair.py
python handover.py
python eight_tools.py
```

The last two commands start disposable loopback servers with AI disabled. `handover.py` compares all five example workflows with the three primary APIs and exercises the original handover. `eight_tools.py` compares every bundled specialist case with its standalone API. It then exports eight native inputs from LAB-008, opens them in separate applications, compares their findings or handover draft, exports eight scoped files and reconstructs LAB-008 from a different active case. These tests cover synthetic inputs only.
