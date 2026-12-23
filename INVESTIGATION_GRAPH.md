# Interactive Investigation Graph · 互動調查關聯圖

**ClosureLens v2.0** · [Setup / 本機設定](RUNBOOK.md) · [English report](samples/workflow/eight-en.pdf) · [繁中報告](samples/workflow/eight-zh-HK.pdf) · [Mobile / 手機預覽](samples/workflow/graph-mobile.png)

Start the local service with `python app.py` after installing the [requirements](requirements.txt). Open the [English graph in UTC](http://127.0.0.1:8766/workflow?case=05-soc&tab=graph) or [繁中關聯圖（香港時間）](http://127.0.0.1:8766/workflow?case=05-soc&tab=graph&lang=zh-HK&zone=HKT). The example uses synthetic IBM QRadar, Microsoft Sentinel, Splunk and Elastic export formats. It needs no SIEM connection, external graph service or AI model.

安裝依賴套件後執行 `python app.py`，在統一儀表板選擇「關聯圖」。四個平台均為離線格式模擬。資料只來自合成個案，毋須登入 SIEM、啟動其餘七個服務或開啟本機 AI。請只在本機使用。

## A 90-second investigation · 90 秒示範

| Select / 選擇 | What to check | 覆核重點 |
| --- | --- | --- |
| **Sign-in / 成功登入** | QRadar E2 and Elastic E3 describe AR-11 at 10:01 UTC. Open either receipt or a MissedSignal replay. Count one sign-in. | QRadar 和 Elastic 同時記錄 AR-11。香港時間 18:01 只有一次登入，點選便可查閱兩份證據及規則重播。 |
| **Delivery / 送達** | Sentinel recorded a forwarding rule at 09:42. Splunk recorded T01 at 09:47. The first paired delivery predates the first observed sign-in by 14 minutes. Look for earlier sessions before attributing the change. | 香港時間 17:42 出現轉寄規則，17:47 有送達紀錄，比首次觀察到的登入早 14 分鐘。先查更早的登入及工作階段，時間先後不足以證明因果。 |
| **Destination / 目的地** | M02 has an independent match. M06 still needs corroboration. Inspect two critical assets with past connections before considering a block. | M02 有獨立佐證，M06 仍須跟進。考慮封鎖前，先核對兩個曾連線至該網域的關鍵資產。 |
| **Tools / 工具** | Follow a line, open a tool and check what it contributes. Hand over work in the normal workflow and revisit the graph to see its status. | 點選連線兩端，查看工具的分析及限制。經原有流程交更或附上證明後，回到圖上查看工作狀態。 |

![Eight tools on synthetic case LAB-008 / 八個工具與合成個案的關係](samples/workflow/graph-tools.png)

## How the tools connect · 八個工具如何配合

| Tool | Question | 解決的問題 |
| --- | --- | --- |
| MissedSignal | Did data arrive too late for the rule to match? | 日誌是否太遲到達，令規則錯過事件？ |
| ClosureLens | Does the available evidence support the proposed closure? | 現有證據是否足以支持結案？ |
| ExposureLedger | Which forwarded messages have delivery traces and independent receipts? | 哪些外寄郵件有送達紀錄及獨立佐證？ |
| BlockImpact | Which services previously contacted the destination? | 封鎖目的地可能影響哪些服務？ |
| SightImpact | Which detection checks would lose coverage under a proposed change? | 擬議變更會令哪些偵測失去覆蓋？ |
| QueueTwin | How much work might remain under a staffing scenario? | 不同人手安排可能造成多少積壓？ |
| SecondLook | How would another analyst assess the evidence in a practice exercise? | 如何演練第二位分析員的獨立判斷？ |
| ShiftTrace | Which tasks still need an owner or proof of completion? | 哪些交更工作仍欠負責人或完成證明？ |

## Reading the graph · 閱讀關聯圖

- **Evidence / 證據** shows four events per page, in time order. Filter by platform, event, receipt ID, rule, message or destination. The inspector retains corroborating receipts from other platforms. Time comparisons and reports cover the whole case.
- **Tools / 工具** shows all eight positions. A faded node has no linked study. Solid lines identify matching records or recorded work. Dashed lines show context, a model or training. Select a node and read **Connections** for the specific relationship.
- **Controls / 操作** include arrow keys, Enter, a text list, zoom and focus view. Escape leaves focus view. Selecting a time in the banner clears filters and jumps to that event.
- **Reports / 報告** opens the existing masked HTML and PDF options. Technical reports include counts and, when available, the two times. Screenshots, the live inspector and case snapshots can display identifiers. Use the synthetic example for presentations.

「證據」每頁依時間列出最多四個事件。按平台篩選後，詳情仍保留其他平台的佐證，時間比較和報告則涵蓋整宗個案。按時間可清除篩選並跳至相應事件。支援方向鍵、Enter、清單、縮放及專注檢視，按 Esc 可退出專注檢視。

「工具」的實線表示紀錄配對或已登記工作，虛線表示參考、試算或演練。淡色節點代表該項分析未連結。技術報告只顯示統計及可核實的時間，畫面、截圖及快照則可能包含識別資料。對外示範請使用合成個案。

## Evidence rules · 證據配對原則

1. [The projection](workflow/graph.py) reads validated evidence available by the review cutoff. The event window includes its start and excludes its end. The same source and event ID count once across receipts. Incomplete coverage can leave earlier events unseen.
2. A replay reference requires the same SIEM profile, explicit event ID and instant. A run with generated IDs or an ambiguous match across sources is excluded from the join. A replay provides context and cannot independently confirm delivery.
3. A confirmed external delivery uses the transport trace ID and delivery instant paired with a received mail forwarding event. The interval compares the first such delivery with the first observed successful sign-in. Missing evidence leaves the comparison empty. A domain match establishes historical contact only.
4. A case snapshot stores the original inputs and history. The graph is rebuilt on open and after changes. Filtering, navigating and zooming leave case decisions and assignments unchanged. Model output cannot create links, approve closure, change rules or block a destination.

只計入截止前收到、落在覆核時段內的事件，包含起點但不包含終點。相同來源及事件編號只計一次。規則重播須符合平台、明確事件編號和同一時刻，略過自動生成編號及有歧義的配對。送達時間採用運輸追蹤紀錄，須另有相符的郵件轉寄證據。缺少任何一端便不作時間比較。關聯圖隨個案重建，不能更改結案決定、規則或封鎖設定。

The hosted interview's **Graph** link opens a fresh LAB-008 tab with the selected language and time zone. The portable interview HTML retains the separate offline walkthrough and masked reports. Use the local dashboard for interactive exploration.

在本機面試示範按「關聯圖」會另開原始 LAB-008，沿用目前語言和時區。單檔 HTML 保留離線導覽及遮蔽報告，互動關聯圖在本機儀表板內操作。

## Verification · 驗證

Run `python -m unittest test_graph` for projection, reopen and masked report checks. With the [browser prerequisites](RUNBOOK.md) installed, `python smoke.py` exercises the eight tool links, four simulated formats, both languages, keyboard navigation, narrow screens, pagination, report exports and unchanged case snapshots. These checks cover the supplied offline scenarios.

使用 `python -m unittest test_graph` 驗證配對、重新開啟及報告遮蔽，再執行 `python smoke.py` 測試實際瀏覽器操作。測試範圍為離線模擬，並無連接正式 SIEM。
