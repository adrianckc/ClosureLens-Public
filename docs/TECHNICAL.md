# ClosureLens 2.1.0 technical guide

Use one checkout for the following steps. These instructions include [2.1.0 release changes](../CHANGELOG.md). See [the source and data flow diagram](REPLAY.md) and [engine packaging](ENGINE.md). The v2.0 source has a different package layout.

[Overview](../README.md) · [繁體中文](../README.zh-HK.md) · [Portfolio](https://github.com/adrianckc/SOC-Investigation-Portfolio)

## Interactive Investigation Graph

Open the [graph walkthrough](../INVESTIGATION_GRAPH.md) for matching rules and a bilingual demo. [The server](../workflow/graph.py) builds a read-only projection from the validated case. [The dashboard](../InvestigationGraph.tsx) follows references into the existing evidence, replay and study views. There is no separate graph database. Opening a saved case recalculates the graph. The masked technical report preserves aggregate counts and times without including the raw identifiers.

Run `python -m unittest test_graph` to check evidence boundaries, uncertain matches, saved case compatibility and bilingual output. The standard browser suite includes [graph navigation and responsive checks](../graph_smoke.py). The [deployment verifier](../verify_deployment.py) checks the bundled graph with AI disabled.

## Can we still close the case after new evidence arrives?

Compare the 10:06 UTC review with the 10:08 receipt. EV-01 is a sign-in at 10:01. Trace the changed claim back to the evidence ID and check which questions still need an owner.

One of two claims is supported, one changes and two blockers remain. A human reviewer makes the final decision.

## Scope and data flow

This is an independent offline simulation using synthetic data for **IBM QRadar · Microsoft Sentinel · Splunk · Elastic**. The names identify export formats. The tests use no customer logs, vendor credentials, live queries or control actions. They establish the results of the included fixtures only.

1. The React and TypeScript client sends a local request to `app.py`. The [checked-in interface](../static/) runs without Node at runtime.
2. `POST /import` accepts a case and an upload object. The deployment check recreates the `evidence` data from the four export shapes, checks the row count and compares the resulting metrics. The four fixtures use QRadar `events`, Sentinel `tables`, Splunk `results` and Elastic `hits.hits` envelopes.
3. `closurelens_review/` checks citations and time boundaries and compares judgments. `quality.py` and `engine.py` keep the existing host imports. `workflow/` runs the combined dashboard with seven local engine snapshots. `verify_engines.py` checks their source digests. ShiftTrace can receive the open checks.
4. `reporting.py` prepares English and Traditional Chinese reports. Review the underlying evidence and scope before acting on a result.

## Docker Compose

Use Linux containers and Compose v2 with `--wait`. The initial build downloads the pinned Python base image, packages, Chromium headless shell and CJK fonts. The examples run offline once built. The model service is optional.

```sh
docker compose config --quiet
docker compose up --build --wait --wait-timeout 120
```

Open [http://127.0.0.1:8766](http://127.0.0.1:8766). Open the [combined dashboard](http://127.0.0.1:8766/workflow) or the [guided interview](http://127.0.0.1:8766/workflow/interview). All eight engines run in this process. The other seven servers can stay stopped.

The default host binding is `127.0.0.1:8766`. The container runs as UID 10001 with a read-only root filesystem, temporary space in `/tmp`, all Linux capabilities dropped and privilege escalation disabled. The [build allowlist](../.dockerignore) limits the files sent to the builder. The service is intended for one local user. Keep it off shared networks.

For a port conflict, set `CLOSURELENS_PORT` to a free local port before starting Compose. Use the same port for the browser and verification command. Stop the app with `docker compose down`. Downloaded reports and browser data can remain on your machine after shutdown.

## Python and the first case

Use a Python 3.12 virtual environment in the checkout. Activate it before the following commands. The second command prints the findings as JSON. The third starts the browser workspace. Stop it with Ctrl+C.

```sh
python -m pip install -r requirements.txt
python app.py "examples/01 Late evidence.json"
python app.py
```

The fixture is [examples/01 Late evidence.json](../examples/01%20Late%20evidence.json). Use `GET /examples` to list cases, `GET /schema` for field types and `GET /health/ready` for readiness. Send local POST requests as JSON with `X-Local-Review: 1`. `POST /analyze` accepts the case itself. `POST /reports/html` and `POST /reports/pdf` accept `case` and `options`, with `language` set to `en` or `zh-HK` and `masked` set to `true`. PDF generation in a Python environment requires the browser dependencies below.

## Verification

With the default Compose service running and the Python requirements installed, run `python verify_deployment.py --port 8766 --pdf` from the checkout. It checks the service and engine versions, rejects an invisible subject, replays synthetic exports, confirms AI is off and checks both HTML and PDF languages. The command targets loopback only. If the version or subject check fails, rebuild from the intended checkout and check the port.

The quick start uses `requirements.txt` for both the app and the tests. Starlette's [TestClient](https://github.com/Kludex/starlette/blob/1.11.2/starlette/testclient.py#L25-L44) uses `httpx2`. The application and sibling scripts import `httpx`. For runtime only, install `requirements-runtime.txt`, or `requirements-pdf.txt` for the runtime with Playwright. Neither includes the test client dependency. Install both `requirements.txt` and `requirements-pdf.txt` for the full test suite with browser support.

For a full development check, use Python 3.12 and Node.js 22. On Linux, install Chromium's system dependencies as needed. On Windows the existing browser tests select Microsoft Edge. The following steps run from the checkout.

```sh
python -W error -m unittest -v
python verify_engines.py
python interview.py check
python portfolio.py
npm ci --ignore-scripts
npm run build
python -m pip install -r requirements-pdf.txt
python -m playwright install --only-shell chromium
python smoke.py
```

Follow the [integration checks](../INTEGRATION.md#engine-provenance-and-checks) to compare the bundled engines with trusted standalone copies and verify the three- and eight-tool handovers.

## Optional local AI

All analysis, tests and example reports work with AI off. To opt in with a local Python process, first install a compatible model in a local Ollama or other loopback server supporting `/v1/chat/completions`. Substitute its actual name in a fresh PowerShell window. A model can suggest review questions. The engine produces the findings independently.

```powershell
$env:SOC_LOCAL_MODEL = 'your-installed-local-model'
$env:SOC_LOCAL_PORT = '11434'
python app.py
```

Close that shell and restart without `SOC_LOCAL_MODEL` to return to the default. For an isolated Compose model, see [compose.ollama.yaml](../compose.ollama.yaml). Set `CLOSURELENS_MODEL` and supply both Compose files with `-f compose.yaml -f compose.ollama.yaml`. The model must be available in that service's own volume. The default build does not fetch model weights. Check local model settings and use synthetic data only.

## Privacy and license

Keep raw cases, browser exports and credentials out of Git, public issues and screenshots. A masked report may still contain context. Review every report before sharing.

[Adrian Choy (@adrianckc)](https://github.com/adrianckc) provides the original work under [PolyForm Noncommercial 1.0.0](../LICENSE). Use, modification and sharing are subject to the [license terms](https://polyformproject.org/licenses/noncommercial/1.0.0). When redistributing, pass along the terms or their URL and the [required notice](../NOTICE). Contact the author separately about commercial use. [Third-party notices](../THIRD_PARTY_NOTICES.md) apply to their respective materials.
