# P3-12 工程驗證

所有檢查使用 deterministic synthetic fixtures；沒有取得新的模型假說回答或語義評分。

| 驗證 | 實際結果 | 依據 |
| --- | --- | --- |
| 修改前基線 | 12 項斷言通過、63 份檔案 hash 不變 | original v1/v2、independent 與完整直接 request bytes |
| 首次聚焦執行 | 92 passed、8 fixture setup errors，保留失敗 | response file 尚未存在便驗證 path |
| 修正後聚焦執行 | 100 passed、0 errors/failures/skips；68 份 hash 不變 | 48 新政策測試 +52 舊政策測試 |
| 九套整合回歸 | 411 passed、0 errors/failures/skips；55 份 hash 不變 | 含聚焦套件、core、actions、review、trial、handoff 與來源框路由 |
| 分離相容性探測 | 105 checks passed | 直接 bytes、舊 fingerprints、三階段替換與獨立 inventories |
| 分離程式／方法覆核 | 通過，無阻擋 | 九份 code/test/method files、實際 tests/JUnit 與探測收據 |

411 包含 100，重複執行不增加獨立樣本。pytest 整合耗時 109.58 秒；runner 耗時 110.069 秒。保留一項原有第三方 anyio pytest alias deprecation warning；沒有因此改動專案或依賴。執行環境 Python 3.12.16、pytest 9.2.0、pydantic 2.13.4。這些是已觀測工程環境，非 provider 模型遙測。

修正後聚焦 receipt SHA：`e651c6dd625ebb272becbcb54cc3ce384fc5ee80ef930dbc9c81ad9f261a5429`。整合 receipt SHA：`884f047329357a75915822bb4260c53292743628c7192cd1d066e6c1e0b14bd0`；actual stdout SHA：`5394106e2a53ed7e6ec2b62668d316d2b3882dded75a0cb515e3773a2eb69970`。分離覆核 receipt SHA：`d2fdbea356e418dfbaa9b6ebd4b0ad2b36d77e618a8c27e7c60128e60435056e`。

新政策文字與五份方法檔在成功測試期間保持固定。測試沒有新增語義過濾、補寫 candidate 或根據 hidden reference 加引用。工程通過不證明模型會遵守提示，也不證明每一個引用的語義支持。GitHub CI 必須以實際 PR head 的 checks 為準，不以本機測試冒充 CI 通過。
