# Contributing to ClosureLens

Start by reproducing [one changed verdict](docs/REPLAY.md) on your own machine. An actionable report of a confusing step or an unexpected decision is valuable. Contributions are voluntary. The current code is source-available under [PolyForm Noncommercial 1.0.0](LICENSE). Keep the [required notice](NOTICE). Only offer material you have authority to contribute under the applicable terms. Discuss third-party provenance and license questions before sending code.

## What to report

- Search [existing issues](https://github.com/adrianckc/ClosureLens-Public/issues) first. For a non-security failure, [report a bug](https://github.com/adrianckc/ClosureLens-Public/issues/new?template=bug_report.yml). For an unmet workflow, [suggest a feature](https://github.com/adrianckc/ClosureLens-Public/issues/new?template=feature_request.yml). For security concerns use [SECURITY.md](SECURITY.md).
- Prefer a built-in example name, version, runtime, expected counts, observed counts and the first failing step. Include whether AI was disabled and whether the run used Python or Compose. Do not attach exports, report files, full console output, names, screenshots or secrets.
- Useful early contributions include improving one unclear step, reproducing Windows or Linux setup, explaining one gap or adding a small synthetic counterexample. Describe how a different result would change an analyst's decision.

## Preparing a local change

Use a topic branch, a fresh Python 3.12 environment and the checkout's [Quick Start](README.md#reproduce-a-changed-verdict). Keep models disabled. Begin with a failing test for a demonstrated problem. Preserve the original six examples and the half-open case window. Compare changed behavior with a passing control. Run these commands from the root.

```sh
python -m pip check
python app.py "examples/01 Late evidence.json"
python -m unittest -v
python verify_engines.py
python interview.py check
python benchmark.py --rows 200 2000 --repeats 2
```

- For core changes [build and install a wheel outside the source tree](docs/ENGINE.md#build-boundary). Keep presentation, SIEM adapters, bundled tools and network clients outside that package.
- For UI or report changes use the locked build and browser checks in the [technical guide](docs/TECHNICAL.md#verification). Check English and zh-HK, narrow and wide layouts, keyboard access, local AI off and masked outputs. Explain any regenerated artifact. Avoid modifying snapshots by hand. Follow [engine provenance](INTEGRATION.md#engine-provenance-and-checks) when updating a pinned tool.
- For container changes use the [deployment check](docs/TECHNICAL.md#docker-compose) and always stop the disposable stack. Never publish an image as a side effect of testing.

Keep the change narrow. Describe the observed issue, scope, tests actually run, remaining limitations, privacy checks and rollback in the PR. Do not claim production parity from simulated formats. A reviewer must inspect the evidence and rerun relevant checks before merging.

## 香港繁體中文

歡迎用內置合成個案重現問題，說明哪一步最難理解、預期有幾多項陳述獲支持、實際有幾多項，以及這個差異怎樣影響覆核。請註明版本、系統、執行方式及 AI 狀態。不要附上公司或個人資料、截圖、JSON、憑證或完整日誌。安全問題請按 [私人通報指引](SECURITY.md) 處理。提交修改前先檢查授權、重現問題，並如實列明已完成及未完成的測試。
