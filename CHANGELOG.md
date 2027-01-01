# Changelog

## 2.2.1 · Maintenance / security patch · 2027-01-01

- Harden private local SOC Event Gateway state, secrets and open-file validation across Windows and POSIX. Reject unsafe paths, ownership and permissions, including reparse points and private hard links. Use restricted test secrets and disposable test state.
- The repository CodeQL finding #3 was automatically marked fixed after PR #6; this is not evidence of a previously exposed real credential or a complete security audit.
- Include the intervening interview navigation, keyboard focus, narrow-screen report layout and bilingual documentation fixes.
- No new runtime dependencies, case schema or decision semantics. The separately pinned Review Engine v2.2.0 and existing SOC MCP/Gateway tags are unchanged. Use a fresh private directory and review the gateway-specific requirements before running it.
- The dashboard and optional integrations remain single-user, local-only synthetic simulations, not production security tooling.

### 香港繁體中文

加強選用的本機 SOC Event Gateway 私有檔案、狀態目錄及檔案讀取驗證，拒絕不安全路徑和權限。包括手機導航、鍵盤焦點及報告可讀性修正。原有資料格式、結案判斷與獨立引擎鎖定版本不變；請使用新的私有目錄。

## 2.2.0 · Stable · 2026-12-29

A focused Review UI update for the existing local eight-tool dashboard. It does not change the evidence engine's decision semantics or the standalone ClosureLens Review Engine repository.

- Display failed checks, deferred receipts and decision state before the claims table; clearly distinguish completeness from approval.
- Provide a keyboard-focusable jump to closure checks, receipt search with a visible result count and a clear action that restores focus. Existing evidence and coverage remain visible.
- Preserve the synthetic case schema, review gates, report behavior and optional read-only integrations; no new runtime dependencies. Refresh first-party synthetic samples and portable interview for the release label.
- Use the new persistent browser interaction checks in the locked regression suite. See [candidate validation](docs/UI_REVIEW_CANDIDATE.md).

### 香港繁體中文

覆核頁加入未通過檢查、待納入證據及決定狀態，提醒完整度分數不等於批准。新增結案檢查跳轉及證據紀錄搜尋，清除後焦點回到輸入框。沿用原有證據引擎、覆核門檻、資料邊界及報告規則，無新增執行依賴。獨立 ClosureLens Review Engine repo、Optional SOC MCP Hub 和 Event Gateway release 不變。請用全新目錄及相同版本依賴進行升級。

## 2.1.0 · Stable · 2026-12-25

ClosureLens 2.1.0 brings the local evidence review engine, eight-tool dashboard and bilingual reports into one stable release for offline simulations. In the Late evidence case, trace the sign-in back to receipt E2 and see why a previously supported claim changes. The reviewer still makes the decision.

- Trace each distinct event to its receipts. Separate missing coverage from missing citations and hold approval when known evidence falls after the review cutoff.
- Use the standalone Python wheel for normalized JSON or the dashboard for synthetic exports, the investigation graph and masked English and Hong Kong Traditional Chinese reports. Local AI remains optional.
- Include the RC2 report and interview safeguards. Refresh the eight bilingual HTML/PDF pairs, app preview and offline interview for 2.1.0.

### Changes since RC2

- Use `httpx2` for Starlette's test client. Reinstall `requirements.txt` before testing. CI treats warnings as errors and audits both test and runtime dependencies. Docker keeps the runtime and PDF packages. The standalone wheel still requires only Pydantic directly.
- Check the service release, engine release and subject validation during deployment. Verify the image version in CI. Compare the full evidence trace during handover and require Elastic alongside QRadar, Sentinel and Splunk in the offline comparison. [Use the ClosureLens environment](INTEGRATION.md#engine-provenance-and-checks) to avoid conflicting requirements.
- Apply identifier checks to `subject` and both sides of `additional_checks`. Identifiers need a visible base character and cannot contain surrounding whitespace or non-printable characters. Ignore blank fillers and variation selectors when comparing reviewer labels. The original text of valid identifiers is preserved. Check the source before correcting a copy. Keep the original and review the revised case again.

### 香港繁體中文

2.1.0 正式版整合本機證據覆核引擎、八工具儀表板和雙語報告。以遲到證據個案為例，覆核人可以由登入事件追溯至收據 E2，了解原來獲支持的陳述為何改判。系統會分開列明資料覆蓋及引證缺口，遇到已知但尚未納入覆核截點的證據時，會暫停接受批准。結案仍須由人手決定。

獨立 Python 套件可處理標準化 JSON。儀表板支援合成匯出資料、調查關聯圖及中英文遮罩報告。本機 AI 維持選用。正式版保留 RC2 的報告及面試示範修正，並更新八組 HTML／PDF、程式預覽和離線面試示範。

測試前請用同一個 Python 環境重新安裝 `requirements.txt`。Starlette 測試改用 `httpx2`，Docker 和獨立核心毋須安裝這個測試套件。部署檢查會核對版本和個案範圍，交接測試會比對完整的證據追蹤，涵蓋四種 SIEM 離線模擬格式。

調查對象和自訂檢查的來源、動作都要有可見字元，不可前後留有空白或含不可列印字元。比對覆核人姓名時會忽略空白填充字元和變體選擇符，原文會保留。如舊個案未能通過驗證，請保留原檔，核實來源後在副本修正，再交由覆核人檢查。已發佈的 RC2 下載檔維持原狀。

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
