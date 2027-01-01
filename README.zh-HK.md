# ClosureLens 結案覆核

[English](README.md) · [技術指南（英文）](docs/TECHNICAL.md) · [八個工具的示範](https://github.com/adrianckc/SOC-Investigation-Portfolio/blob/main/README.zh-HK.md)

收到補交的紀錄後，ClosureLens 協助 SOC 分析員覆核原有證據是否仍足以支持結案。

**[網上試用時間線](https://adrianchoy.xyz/closurelens#try-case)** · [55 秒示範影片（MP4）](https://github.com/adrianckc/SOC-Investigation-Portfolio/releases/download/closurelens-demo-v2.2.0-cinetic/ClosureLens_v2.2.0_Cinetic_LinkedIn_55s.mp4)

## LAB-008 可以結案嗎？

轉寄電郵在 **09:47 UTC** 送達外部地址。紀錄中首次成功登入的時間是 **10:01**。這次登入能解釋電郵為何被轉寄嗎？

三分鐘合成案例練習，毋須安裝軟件。

1. 選取 **Event time**（事件時間），找出轉寄規則的修改時間和首封電郵的送達時間。
2. 切換至 **Receipt time**（收到紀錄的時間）。QRadar 和 Elastic 記錄了一次還是兩次登入？
3. 決定是否結案。你會先補查哪一項紀錄？

<details>
<summary>查看判斷及證據</summary>

建議暫緩結案。轉寄規則在 09:42 被修改，五分鐘後電郵送達。QRadar 和 Elastic 記錄的是同一次登入，比送達時間遲了 14 分鐘。要查明誰修改了規則，還要翻查較早的登入紀錄及規則變更的審計紀錄。

想留待日後再練習，可按 Star 收藏這個專案。如有步驟不清楚，歡迎用合成示例[提出建議](CONTRIBUTING.md)。

</details>

[下載面試示範（ZIP）](https://adrianchoy.xyz/assets/ClosureLens-Interview.zip) · [解壓及開啟方法](#離線面試示範) · [用 Python 重播另一宗個案](#三步重現一次改判)

**四平台離線模擬**　IBM QRadar · Microsoft Sentinel · Splunk · Elastic

這是獨立開發的模擬項目。平台名稱代表匯出檔案的格式。所有示範都使用合成資料，毋須 SIEM 帳戶、真實日誌或本機模型。測試只核實已列出的情境，沒有連接正式環境、執行即時查詢或修改保安設定。

**[v2.2.1 正式版](https://github.com/adrianckc/ClosureLens-Public/releases/tag/v2.2.1)** 沿用 [PolyForm Noncommercial 1.0.0](LICENSE) 源碼可閱授權。開啟舊個案前，請先閱讀[更新及升級指引](CHANGELOG.md)。請在同一版本的原始碼或解壓目錄執行所有指令。

## 2.2.1 更新

此維護版加強選用的本機合成 SOC Event Gateway 私有檔案與狀態目錄保護，並包括先前手機面試導航、報告可讀性及焦點修正。獨立鎖定的 Review Engine v2.2.0 不變。詳見[版本記錄](CHANGELOG.md)。

## 2.2.0 覆核介面

覆核頁先顯示未通過檢查、待納入證據及決定狀態，再查看陳述和證據。新增快速跳轉至結案檢查、證據搜尋和鍵盤焦點回復。完整度分數不等於批准。除版本標籤外，證據引擎、個案格式及人工結案門檻保持原樣。[候選版驗證](docs/UI_REVIEW_CANDIDATE.md)。 [查看合成案例覆核畫面（英語）](docs/review-overview.png)。

## 三步重現一次改判

使用 Python 3.12 或 3.14，在新目錄執行以下指令。首次安裝需要下載套件或使用已準備好的本機套件庫，之後可離線運行。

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

預期有 **1 項陳述獲支持、1 項改判、2 個阻礙結案的原因**。10:01 UTC 的登入紀錄到 10:08 才收到，推翻初審的「零次成功登入」。MFA 拒絕次數仍有證據支持。依次查看 `trace.facts`、`trace.judgments`、`trace.missing` 及 `review.holds`。即使舊截點沒有阻礙，已知尚待納入的證據或缺口確認仍會暫停批准。請先推進截點並重新覆核。

[用 CSV 或 JSON 重播](docs/REPLAY.md) · [獨立核心](docs/ENGINE.md) · [疑難排解](RUNBOOK.md#first-run-checks) · [版本紀錄](CHANGELOG.md) · [參與貢獻](CONTRIBUTING.md) · [安全通報](SECURITY.md)

## 互動調查關聯圖

**點解郵件比首次觀察到的成功登入早 14 分鐘送達？** 在合成個案 LAB-008，Sentinel 記錄了 17:42 的轉寄規則，Splunk 有 17:47 的送達證據。QRadar 和 Elastic 都記錄了 18:01 的同一次登入。以上均為香港時間。

按下方步驟啟動 Docker 或 Python 後，便可使用本機連結。

[開啟本機關聯圖](http://127.0.0.1:8766/workflow?case=05-soc&tab=graph&lang=zh-HK&zone=HKT) · [90 秒示範及配對原則](INVESTIGATION_GRAPH.md) · [八個工具](samples/workflow/graph-tools.png) · [手機預覽](samples/workflow/graph-mobile.png) · [繁中遮蔽報告](samples/workflow/eight-zh-HK.pdf)

![四平台的離線模擬證據，以及欠缺獨立佐證的郵件和關鍵資產](samples/workflow/graph-zh-HK.png)

選擇「證據」可核對收件紀錄及重播規則。「目的地」顯示 M06 仍欠獨立佐證，以及曾經連線的兩個關鍵資產。切到「工具」可直接打開八個工具的分析。實線表示紀錄配對或已登記工作，虛線表示參考、試算或演練。時間先後不足以證明因果，關聯圖不能批准結案或修改 SIEM。

## 收到補充證據後，仍然可以結案嗎？

選擇 [`01 Late evidence`](examples/01%20Late%20evidence.json)。比較 10:06 UTC 的初審和 10:08 收到的補充證據。EV-01 是一宗 10:01 的成功登入。循證據編號查明哪一項判斷改變，再確認尚待跟進的工作由誰負責。

**預期結果**

兩項判斷中有一項獲證據支持，一項有變，仍有兩個問題妨礙結案。最終決定由覆核人員作出。

## 離線面試示範

[下載離線面試示範（ZIP）](https://adrianchoy.xyz/assets/ClosureLens-Interview.zip)，解壓後在電腦瀏覽器開啟 HTML，再按「繁中」。如要直接下載 [HTML 原始碼](samples/workflow/ClosureLens-Interview.html)，電腦選 **Download raw file**，手機在檔案工具列選 **⋯ → Download**。

## 用 Docker Compose 啟動

使用 Linux 容器及支援 `--wait` 的 Docker Compose v2。首次建置會下載指明版本的 Python 基礎映像、套件、Chromium 無頭瀏覽器及中日韓字型。完成建置後即可離線操作示範。

```sh
docker compose config --quiet
docker compose up --build --wait --wait-timeout 120
```

開啟 [http://127.0.0.1:8766](http://127.0.0.1:8766)。開啟[統一儀表板](http://127.0.0.1:8766/workflow)或[互動面試示範](http://127.0.0.1:8766/workflow/interview)。一個服務已載入八個引擎，毋須另行啟動其餘七個服務。

預設只在 `127.0.0.1:8766` 提供服務。如連接埠已被佔用，啟動前可把環境變數 `CLOSURELENS_PORT` 改為其他可用連接埠，並同步修改網址及驗證指令。完成後執行 `docker compose down`。已下載的報告及瀏覽器儲存的資料仍可能保留。

容器使用 UID 10001，根檔案系統唯讀，暫存資料寫入 `/tmp`。Compose 移除 Linux capabilities 並禁止提升權限。[建置清單](.dockerignore)限制交給建置工具的檔案。系統供單一本機用戶使用，請避免對外開放。

## 用 Python 重現首個個案

在這個目錄建立並啟用 Python 3.12 虛擬環境。第二行會輸出 JSON 分析結果，第三行會啟動網頁。按 Ctrl+C 停止服務。

```sh
python -m pip install -r requirements.txt
python app.py "examples/01 Late evidence.json"
python app.py
```

## 程式架構與資料流程

1. React 及 TypeScript 介面向本機 `app.py` 發出請求。[已建置的前端](static/)可直接使用，啟動時毋須安裝 Node.js。
2. `POST /import` 接收個案及匯入設定。部署測試從四種格式重建 `evidence` 資料，核對行數及分析指標。 四種模擬資料分別採用 QRadar 的 `events`、Sentinel 的 `tables`、Splunk 的 `results` 及 Elastic 的 `hits.hits` 結構。
3. `closurelens_review/` 核對證據引用、時間界線及兩次判斷。`engine.py` 及 `quality.py` 保留舊有匯入方式。`workflow/` 載有統一儀表板及七個本機引擎副本，`verify_engines.py` 核對來源檔案的摘要值。未完成的核實工作可交給 ShiftTrace。
4. `reporting.py` 產生英文和香港繁體中文報告。作出決定前，請核對原始證據及收集範圍。

| 本機 API | 用途 |
| --- | --- |
| `GET /health/ready` | 檢查服務能否接收個案 |
| `GET /examples`、`GET /schema` | 查看示範個案和欄位要求 |
| `POST /analyze` | 提交個案 JSON，重現分析結果 |
| `POST /reports/html`、`POST /reports/pdf` | 傳入 `case` 和 `options`，將 `language` 設為 `en` 或 `zh-HK`，將 `masked` 設為 `true` |

本機 POST 請求使用 JSON，並須加入 `X-Local-Review: 1` 標頭。以 Python 直接產生 PDF 需要下列瀏覽器套件。

## 如何驗證

安裝 `requirements.txt` 所列的 Python 套件後，保持預設 Compose 服務運行，在原始碼目錄執行 `python verify_deployment.py --port 8766 --pdf`。這項測試會核對服務和引擎版本、個案範圍驗證、四種格式重播、預設關閉 AI，以及中英文 HTML 和 PDF 輸出。

`requirements.txt` 包含應用程式和測試所需的套件，包括 Starlette 測試用的 `httpx2`。只執行程式可用 `requirements-runtime.txt`，要直接輸出 PDF 可用 `requirements-pdf.txt`。後兩者均不包含測試套件。要一併測試和輸出 PDF，請在同一環境安裝 `requirements.txt` 和 `requirements-pdf.txt`。

開發測試使用 Python 3.12 及 Node.js 22。Linux 可能需要另裝 Chromium 的系統套件。Windows 的瀏覽器測試會使用 Microsoft Edge。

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

統一儀表板只需 ClosureLens。要測試獨立程式之間的交接，請按[來源清單](docs/SOURCES.md)將另外七個可信的公開版本放在同一父目錄，保留預設的 `-Public` 名稱。它們指定的 FastAPI 版本有別於 ClosureLens，交接測試請只用上面準備好的 ClosureLens 環境。依次執行 `python verify_engines.py --siblings`、`python check_pair.py`、`python handover.py` 和 `python eight_tools.py`。最後兩項會啟動臨時本機服務，測試完畢後自動關閉。

## 選用本機 AI

分析、報告和測試預設都可以在關閉 AI 的情況下運作。若希望取得補充提示，可在本機啟動已安裝模型的 Ollama，或支援 `/v1/chat/completions` 的本機服務。在新的 PowerShell 視窗把下列模型名稱改成已安裝的名稱。分析結果由規則引擎獨立計算。

```powershell
$env:SOC_LOCAL_MODEL = 'your-installed-local-model'
$env:SOC_LOCAL_PORT = '11434'
python app.py
```

關閉該視窗，在沒有設定 `SOC_LOCAL_MODEL` 的環境重新啟動即可回復預設模式。要在容器內選用 Ollama，可參考 [compose.ollama.yaml](compose.ollama.yaml)，設定 `CLOSURELENS_MODEL`，以 `-f compose.yaml -f compose.ollama.yaml` 同時載入兩份設定。模型需要預先存放在該服務的專用資料卷，預設建置不會下載模型權重。請先核對模型服務設定，並只使用合成資料。

## 私隱、署名及授權

請勿將真實個案、匯出檔案、憑證或公司資料加入 Git、公開討論或截圖。即使報告已遮蔽識別資料，分享前仍須核對內容。

作者為 [Adrian Choy（@adrianckc）](https://github.com/adrianckc)。原創部分採用 [PolyForm Noncommercial 1.0.0](LICENSE)。在[條款](https://polyformproject.org/licenses/noncommercial/1.0.0)許可的範圍內，可作非商業使用、修改及分享。轉發時請附上條款或網址，並保留[指定署名](NOTICE)。商業用途請先與作者另議。[第三方內容](THIRD_PARTY_NOTICES.md)沿用各自的授權。
