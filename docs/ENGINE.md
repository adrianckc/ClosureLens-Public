# ClosureLens Review · local evidence engine

**Development after RC2.** The package version remains `2.1.0rc2`. The code is source-available under [PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0). Required Notice: Copyright (c) 2026 Adrian Choy (@adrianckc). For commercial use contact the author separately. This package is not published to PyPI.

Review structured synthetic cases without the web server, seven tool snapshots, browser, AI or network access. The only direct runtime dependency is Pydantic. Use Python 3.12 or newer and a fresh virtual environment. From the checkout root run the following commands.

```sh
python -m pip install .
python -m closurelens_review "examples/01 Late evidence.json"
python -m unittest -v test_standalone
```

To prove installation independently, copy only `test_standalone.py` and the example to a new temporary folder. Change into that folder and use the **installed environment's Python**. The module also accepts a JSON path through the `closurelens-review` console entry point. It writes unmasked JSON to stdout. Success means the analysis completed. Check the review fields even on exit 0. Invalid input exits 2.

```python
from pathlib import Path
from closurelens_review import analyze
from closurelens_review.reader import read_case

report = analyze(read_case(Path("examples/01 Late evidence.json")))
print(report["metrics"])
print(report["changes"])
print(report["trace"]["missing"])
```

## Reading the result

Use exact identifiers for the subject, extra check names and evidence. Use at least one visible base character. For example, a combining accent on its own is insufficient. The engine preserves the original characters for matching and hashing. Reviewer names have separate comparison rules and remain self-declared.

- **Facts** are distinct events recorded by the cutoff. Match by logical source and event ID within a single scoped case. The same pair with conflicting action or time is invalid. Equivalent timezone offsets describe the same instant. Different IDs or sources stay separate. No fuzzy joins.
- **Receipts** are ordered by receipt time then ID. Each event in `trace.facts` points to zero-based positions in `trace.receipts` in this result only. Repeated rows do not add votes. `import_hash` is a supplied digest of the imported text, or null. It cannot authenticate the collector, reviewer or export completeness.
- **Judgments** link claim IDs, cited receipt IDs and the computed verdict. The complete counts and coverage live in `claims` and `sources`. A positive policy indicator can block review even when its count is correct.
- **Missing evidence** includes uncovered source intervals, missing checks, unusable references and observed events omitted from citations. Look at `trace.missing.citation_intervals` by claim when the sources are complete but the specific receipts cited leave a hole. Inspect `review.holds` separately. Known receipts or confirmed gaps beyond the cutoff prevent approval without being used to infer what happened earlier. Advance the cutoff and recheck the source. The illustrative score alone never authorizes action.
- **Context** includes optional normalized handoff assertions. They cannot create case events. The library validates existing decision records, but cannot authenticate a person or issue an operational approval. It has no HTTP listener, storage, SIEM client, vendor export reader, ticket integration or model runtime.

LAB-001 starts with two supported zero-count claims. The later receipt E2 changes C0 from SUPPORTED to CONTRADICTED. C1 remains supported. The review requires human attention for both the contradiction and the observed authentication success. JSON contains case identifiers. Do not attach it to a public issue.

## 香港繁體中文

這是 RC2 後的開發版本，版本號仍為 `2.1.0rc2`，沿用 PolyForm Noncommercial 1.0.0。只需安裝上面的核心套件，即可用合成個案離線覆核。毋須啟動網頁、其他七個工具或模型。調查對象、自訂檢查和證據識別碼都要有可見字元，原文會保留作比對及計算摘要。

先看 `trace.facts` 的事件時間，再按索引對照 `trace.receipts` 的接收時間。兩份匯出可能來自同一筆事件，不能當作兩個獨立證人。`trace.judgments` 列出判斷及引證，`trace.missing` 列出缺口。另須查看 `review.holds`，確認有沒有尚未納入的收據或缺口確認紀錄。原始 JSON 包含識別資料，只可在本機使用。只有人工覆核人可以作決定，工具不會更改工單或 SIEM。

## Build boundary

From a clean checkout, verify the wheel contents, license notices, installed interfaces and isolated tests with the two commands below. These steps require pip and venv. The second command accepts `--wheelhouse DIR` for a local directory of dependency wheels. Use an empty output directory before building.

```sh
python -m pip wheel --no-deps --wheel-dir dist .
python verify_wheel.py dist
```

The wheel contains only `closurelens_review`, metadata and notices. Dependencies must be installed separately for offline use. Keep this wheel local. Do not upload an sdist, which has a different file selection process. Existing users can continue calling `engine.analyze` in the checkout. The complete application also adds an input digest in its CLI/API wrapper and provides vendor imports and masked reports.
