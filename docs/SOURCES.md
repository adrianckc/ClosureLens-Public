# Engine sources · 引擎來源

The dashboard imports the seven bundled snapshots locally. Each link points to the exact public revision used for comparison.
儀表板會在本機載入七個引擎副本。下列連結指向比對時使用的公開版本。

| Engine · 引擎 | Public revision · 公開提交 | Files · 檔案 |
| --- | --- | --- |
| MissedSignal | [`66c1c3e1adf6`](https://github.com/adrianckc/MissedSignal-Public/tree/66c1c3e1adf6fa12ba3c4c114dfd33eacad7ed80) | [engine.py](../workflow/upstream/missedsignal/engine.py), [adapters.py](../workflow/upstream/missedsignal/adapters.py), [diagnostics.py](../workflow/upstream/missedsignal/diagnostics.py), [sigma_rules.py](../workflow/upstream/missedsignal/sigma_rules.py) |
| ShiftTrace | [`e9c76165a46d`](https://github.com/adrianckc/ShiftTrace-Public/tree/e9c76165a46d42625cdfe15655624e7962626a92) | [engine.py](../workflow/upstream/shifttrace/engine.py), [scope.py](../workflow/upstream/shifttrace/scope.py), [extensions.py](../workflow/upstream/shifttrace/extensions.py) |
| BlockImpact | [`fe2c91e929a7`](https://github.com/adrianckc/BlockImpact-Public/tree/fe2c91e929a7287573bf45c1e8201283728e841a) | [engine.py](../workflow/upstream/blockimpact/engine.py), [scope.py](../workflow/upstream/blockimpact/scope.py) |
| ExposureLedger | [`79de9fcef113`](https://github.com/adrianckc/ExposureLedger-Public/tree/79de9fcef113ed01739f1c53c2a910a9b9a39c5f) | [engine.py](../workflow/upstream/exposureledger/engine.py), [scope.py](../workflow/upstream/exposureledger/scope.py) |
| QueueTwin | [`19b443ad2182`](https://github.com/adrianckc/QueueTwin-Public/tree/19b443ad2182fc893e8d5db1fa103760c13678d2) | [engine.py](../workflow/upstream/queuetwin/engine.py), [scope.py](../workflow/upstream/queuetwin/scope.py) |
| SecondLook | [`be8759617f39`](https://github.com/adrianckc/SecondLook-Public/tree/be8759617f39dd940d8aeb4f202955291128fb06) | [engine.py](../workflow/upstream/secondlook/engine.py), [scope.py](../workflow/upstream/secondlook/scope.py), [extensions.py](../workflow/upstream/secondlook/extensions.py) |
| SightImpact | [`31e5133e6cc4`](https://github.com/adrianckc/SightImpact-Public/tree/31e5133e6cc409e3577c23a357f2678a09e32480) | [engine.py](../workflow/upstream/sightimpact/engine.py), [scope.py](../workflow/upstream/sightimpact/scope.py) |

[File digests · 檔案摘要](../workflow/upstream/sources.json) · [Verification script · 驗證程式](../verify_engines.py)

Run `python verify_engines.py` for a standalone check. To compare the seven checked-out public revisions beside this folder, use `python verify_engines.py --siblings`. The verifier accounts for local relative imports.

在此目錄執行 `python verify_engines.py` 可核對內置副本。將七個公開版本置於同一父目錄後，可用 `python verify_engines.py --siblings` 比對原檔。驗證會處理本機相對匯入語法的差異。
