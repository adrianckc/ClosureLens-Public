# Local operation and evidence handling

Use a trusted, single-user workstation with Python 3.12 or newer. Install into a new environment. The React bundles are included. Node is only needed to rebuild them.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python app.py
```

On Linux or macOS use `.venv/bin/python` instead. For the remaining examples use the interpreter with the requirements installed. On Windows, `Start.cmd` starts the local service. Use the URL in the README. Stop with Ctrl+C. Keep the listener on loopback. There is no login, server-side case store or multi-tenant isolation. Do not publish the port.

The [eight-tool SOC dashboard](http://127.0.0.1:8766/workflow) is part of this same service. The [LAB-008 walkthrough](EIGHT_TOOLS.md) needs only this checkout. When updating an older environment, rerun the pinned requirements installation. The [workflow guide](WORKFLOW.md) covers stage exchange, native export, case queue, reports and verification steps. The other checkouts are only needed for [cross-repository comparisons](INTEGRATION.md#engine-provenance-and-checks).

## First run checks

Start from the [three-step install](README.md#reproduce-a-changed-verdict). Use that same interpreter in place of `python` below, or activate the environment. Do not reuse a production environment. Leave both model variables unset for the exercises.

| Symptom | Safe check |
| --- | --- |
| Starlette warns about `httpx` in `TestClient` | Install this checkout's `requirements.txt` with the interpreter running your tests. The PDF and runtime files alone omit `httpx2`. Keep `httpx` for the application. Run `python -W error -m unittest -v` to verify. |
| Missing module, broken dependency or old result | Run `python -V` and `python -m pip check`. Use a fresh venv and the requirements in this checkout. On Linux install your distribution's venv support if missing. On Windows call the venv executable directly. |
| Registry or proxy blocked | Use an approved local wheelhouse for the matching OS and Python with `python -m pip install --no-index --find-links WHEELS -r requirements.txt`. Keep TLS validation enabled. If already installed, uv can install the same pins into the selected venv with `uv pip install --python .venv/Scripts/python.exe -r requirements.txt` on Windows. |
| Console launcher fails inside a Windows sandbox | Try a short, writable local temp path for that process and create a fresh venv. Compare `python -m closurelens_review` with the installed console entry point. Do not weaken endpoint protection. |
| Port already taken | For Python use `python app.py --port 18766`. For Compose set `CLOSURELENS_PORT=18766` in the shell. Use the same loopback port in the browser and deployment check. |
| Rejected import or HTTP 422 | Validate a UTF-8 JSON object, unique keys, finite numbers, mapped column names even for an empty CSV, visible IDs, explicit query status and timestamps with offsets. Do not infer a successful search from an error page. |
| Source complete but claim still blocked | Compare `trace.missing.citation_intervals`, `invalid_refs`, `uncited`, confirmed gaps and `review.holds`. Never move the cutoff merely to clear a warning. |
| Missing PDF renderer or CJK glyphs | Use the masked HTML first. Check the [optional browser setup](docs/TECHNICAL.md#verification) and fonts before trying PDF. Browser checks are separate from the CLI tests. |

See [JSON and CSV replay](docs/REPLAY.md) for a one-row control. 核對 Python 環境及套件後，先用內置合成個案重現。收到 422 時，請檢查時區、引用編號、欄名及查詢狀態。切勿把失敗的查詢當作零結果。

## Import contract

Open **SIEM import**, choose the destination, then choose the source profile. Review the displayed fields and the case scope. Use UTF-8 CSV, JSON or JSONL. Map canonical names to source columns, for example `{"id":"RecordId","time":"EventTime"}` when those fields are in the destination. Literal keys take precedence over dotted paths. Keep offsets in ISO timestamps. Epoch seconds and modern milliseconds are supported for the designated clock. For lists in CSV use `|`. Boolean strings must be `true` or `false`.

| Profile | Container or row shape | Default event clock |
|---|---|---|
| QRadar | Ariel `events` or rows, one event per row | `deviceTime` |
| Sentinel | [Log Analytics table](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/api/response-format), select a table if needed | `TimeGenerated` |
| Splunk | Final results, fields plus rows/columns, JSONL result objects | `_time` |
| Elastic / OpenSearch | `hits.hits[]._source` or rows | `@timestamp` |
| Wazuh | Search hits or rows | `timestamp` |
| Google SecOps | Scoped UDM rows | `metadata.eventTimestamp` |
| ArcSight | Scoped rows | `endTime` |
| Graylog / Sumo Logic | Message envelopes or rows | `timestamp` / `_messagetime` |
| Generic / Custom | Rows or custom object path such as `result.data` | `time` |

These are editable export presets. Confirm the time, aggregation, scope and field meanings for your own SIEM. Enrich the rows with the destination-specific fields before import. Some destinations are inventories with no time field. **Preview import** validates the proposed case and shows the mapped row count, warnings and proposed JSON. **Apply import** replaces the selected table or appends a scoped evidence record where indicated. Recheck linked records from other tables. Save your original input before switching or applying. Unverified data limits inference. The twelve adapter tests exercise synthetic shapes and cannot establish live vendor parity.

The evidence reader is adapted from the [MissedSignal v1.0 adapter](https://github.com/adrianckc/MissedSignal-Public/blob/main/adapters.py). Each repository is self-contained. Versioned fixtures and local tests guard against drift.

## Outputs

- **Save case** and **Export findings** retain raw identifiers and potentially sensitive fields. Keep both outside Git. A SHA-256 input digest covers the parsed, sorted case. It cannot establish authenticity or chain of custody. The import digest covers the submitted UTF-8 text.
- **Reports** recomputes findings. Choose English or Hong Kong Traditional Chinese, UTC or HKT, and a full, executive or technical report. The scripted application is separate from the script-free masked HTML and PDF. Times and small counts may remain identifying. Check the output before sharing.
- CLI usage is `python app.py CASE.json`. Use `--language zh-HK --zone HKT --out review.html` for a new masked file, `--audience technical` for details, or `--out findings.json` for raw results. The CLI refuses to overwrite existing files.
- For direct PDF output install `python -m pip install -r requirements-pdf.txt`. Windows uses installed Edge. On Linux install the browser dependencies and a Traditional Chinese font, then `python -m playwright install --only-shell chromium`. See the [browser setup](https://playwright.dev/python/docs/browsers). If the renderer is unavailable, print the HTML instead.

## Optional on-device AI

The app works without AI. For explicit follow-up questions, start an existing local service with an installed model. This example uses [Ollama's compatible API](https://docs.ollama.com/api/openai-chat-completions) in a fresh PowerShell session.

```powershell
$env:SOC_LOCAL_MODEL = 'qwen3:1.7b'
$env:SOC_LOCAL_PORT = '11434'
python app.py
```

Another local provider must accept non-streaming, unauthenticated chat completions on `127.0.0.1`. The app disables HTTP proxy inheritance and redirects. Check your provider's model location, routing and logging before enabling it. A request uses fixed metric names and numeric values. A report can optionally ask the model to prioritize one existing check. Unknown output and unavailable models leave that selection empty. The model never writes report text, modifies inputs or determines a verdict. Free-text questions are advisory. Clear the two environment variables and restart to disable the integration.

## Checks

```sh
python -m unittest -v
python verify_engines.py
npm ci --ignore-scripts
npm run build
python interview.py check
python smoke.py
```

The browser test needs the optional PDF environment. It starts and stops its own loopback server and exercises both languages and multiple viewport sizes. Use `python smoke.py --refresh` only when deliberately refreshing synthetic screenshots and report fixtures. Review them before committing. The CI workflow compares the checked-in JS and CSS to a locked build.

For [interview mode](EIGHT_TOOLS.md#interactive-interview-mode), open `/workflow/interview` or use **Save offline demo** on desktop. On smaller screens the download is under **Wrap-up**. To regenerate the portable HTML after an intentional source change, run `npm run build` then `python interview.py build`. This overwrites only `samples/workflow/ClosureLens-Interview.html`. Run `python interview.py check`, the tests and the browser exercise again. The portable file embeds the reviewed sample, reports, CSS, JS and third-party notices. Changes to the active dashboard case cannot customize it.

`GET /health/live` and `GET /health/ready` verify process and sample readiness. `GET /schema` describes inputs. `POST /analyze` accepts a case. `POST /import` accepts `case` and `upload` with `target`, `profile`, text `data` and optional `mapping`, `settings`, `path` or `table`. `POST /reports/html` and `/reports/pdf` accept `case` and `options`. POST requests need `Content-Type: application/json` and `X-Local-Review: 1`. Keep the entire body under 4 MB. Browser requests must originate on the same loopback host and port.

## Reproducible local benchmark

```sh
python benchmark.py --repeats 5
python benchmark.py --compact --repeats 5
```

Use the same machine, Python build and dependency set. Compare input hashes first. The six examples check the expected blocker counts. Each timed case has two copies of the same synthetic events across QRadar and Elastic profiles. Exactly half the rows are distinct. The claimed positive count is correct. A required indicator still blocks the review and no decision is recorded.

The default sizes are 200, 2,000 and 20,000 input rows. The harness warms once and checks every repeated output. It reports raw samples and median wall time for `analyze`, plus one separate tracemalloc peak and compact JSON byte counts. The peak excludes process, browser and native allocations. No I/O, export parsing, HTTP, AI or PDF time is included. Compact mode skips only the trace index. High timing variance merits another quiet run, never a claim of production throughput.

## 香港使用提示

先用合成案例試行，再按右上角切換繁體中文和 HKT。匯入前先確認資料屬於同一授權範圍，核對來源時間及欄位。原始 JSON 保留敏感內容。分享前應檢查已遮蔽的中英文報告。預設毋須 AI，所有操作均不會改動外部系統。
