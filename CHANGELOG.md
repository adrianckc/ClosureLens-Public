# Changelog

## 2.1.0rc2 · Release candidate 2 (v2.1.0-rc.2)

### Report and interview safeguards

- Encode the report language and time zone as text when rendering HTML. The API still rejects unsupported values. The same renderer prepares the printable reports.
- Keep the interview link in English or Hong Kong Traditional Chinese, with UTC or HKT. Unexpected time zone selections fall back to UTC. The workflow now builds the query with `URLSearchParams`.
- [PR #2](https://github.com/adrianckc/ClosureLens-Public/pull/2) adds checks for both behaviours. The release refreshes the bilingual report examples and portable interview demo.

### Upgrading from RC1

Use a fresh RC2 directory so the application and bundled browser files stay together. For Docker, run `docker compose up --build` from that directory after stopping the earlier instance. No changes to dependencies, case format or evidence rules are required. Existing downloads retain their original contents. Export a new report with RC2 if needed.

### 香港繁體中文

RC2 會將報告的語言和時區標籤當作純文字輸出。工作流程開啟面試示範時會保留中英文及 UTC 或 HKT 選擇，遇到不支援的時區則採用 UTC。今次亦更新了相關回歸測試、中英文報告範例和離線面試示範。

請將 RC2 解壓到新目錄，避免混用兩個版本的程式和瀏覽器檔案。Docker 用戶請先停止舊版本，再於新目錄執行 `docker compose up --build`。相依套件、個案格式及證據覆核規則維持不變。如需使用新版報告，請重新匯出並保留舊檔。

## 2.1.0rc1 · Release candidate 1 (v2.1.0-rc.1)

### Evidence review

- Separate recorded events, cited judgments and missing evidence. A chronological trace links each distinct event to all available receipts. Inspect missing source intervals separately from incomplete citations.
- Hold a new approval when a known in-scope receipt or confirmed gap falls beyond the cutoff. Historical counts stay unchanged. A reviewer can still return or escalate the case. The UI, team view, combined workflow and bilingual reports identify pending evidence.
- Reject failed or unavailable citations, empty exports with the wrong declared columns, non-finite nested JSON numbers, malformed identifiers and repeated or invisible gap references. Compare reviewer names after Unicode and whitespace normalization.

### Installation and maintenance

- Extract a local Python wheel for normalized JSON review. Keep the original application entry points and the PolyForm Noncommercial 1.0.0 terms. No package registry release is implied.
- Update FastAPI to 0.135.4 and pin Starlette 1.11.2. Recreate the environment when upgrading. The resolved Starlette 0.52.1 used in the reference v2.0 install has published advisories.
- Add Windows and Linux wheel checks, dependency and secret scanning steps, synthetic replay fixtures, a local benchmark, issue forms and reporting guidance.

### Compatibility and upgrade

Existing normalized inputs, API routes, stage protocols, six example outcomes, optional AI defaults and the graph remain in place. New result fields include `trace`, `review.holds` and team `held`. Update strict consumers. Raw JSON is unmasked. Keep an untouched copy of earlier cases. Previously accepted invalid records or an old approval that ignores pending evidence can now fail validation. Review the original evidence independently. Preserve history and prepare a corrected copy for a new review. Never edit historical hashes to force approval.

## 2.0.0 · Public source baseline

[Source snapshot](https://github.com/adrianckc/ClosureLens-Public/commit/4bb57b16e32a25016cb7fb62d0a2ca93c616eb53) includes the interactive investigation graph, eight-tool dashboard, four-profile offline simulation, optional model path, masked bilingual reports and CI. This entry identifies a source revision and makes no assertion of a published GitHub Release.
