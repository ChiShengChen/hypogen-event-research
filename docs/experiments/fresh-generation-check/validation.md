# P3-02 驗證紀錄

日期：2026-12-03（Asia/Taipei）。本文件記錄軟體驗證，不是 Astra 品質跑分或 GitHub CI 結果。

## 必要檢查

新增四個測試模組，使用明確合成的資料、虛構 `.invalid` 來源與程式化回覆。沒有透過測試呼叫模型或網路。

| 測試模組 | 驗證範圍 |
| --- | --- |
| `test_fresh_generation_core.py` | schema、字數／候選／行動限制、既有分支與問題驗證器、不可改寫候選、當時可見證據、延遲發布、兩步參照可達性 |
| `test_fresh_generation_review.py` | 全階段覆核、逐階段引文權限、固定主要集合、零／stop／缺件、機制覆蓋、分項錯誤、不容 fixture 通過 live gate |
| `test_fresh_generation_selection.py` | 固定 240 筆前綴、索引與排除表雜湊、配額／順序／重複鍵、案例與初始 SEC 來源綁定 |
| `test_fresh_generation_trial.py` | 準備、雙臂逐階段前進、分派／重試上限、成功與失敗原文、盲評封存、離線摘要、尚未完成與完整試驗的篡改偵測 |

**四個模組最終合併執行：173 passed、0 failed，52.76 秒。** 機器可讀結果記於 [readiness.json](readiness.json)。測試環境有既有 anyio pytest plugin 的 `CallSpec2` 棄用警告；不將 warning 記為失敗，也不因此修改專案依賴。

執行等價命令：

```bash
python -m pytest \
  tests/test_fresh_generation_core.py \
  tests/test_fresh_generation_review.py \
  tests/test_fresh_generation_selection.py \
  tests/test_fresh_generation_trial.py -q
```

目前工作環境的 pytest 由暫存依賴目錄加入 Python path，沒有修改 repo 的依賴檔。實際命令使用相同四個測試路徑。

## 分離審查及修正

由未編寫本輪實作的工程審查工作，分別檢查 core／selection 與 review／trial 的公平性、資料時點、分母與封存。修正後沒有剩餘阻擋項；公開文件／狀態另經分離核對，138 個本機或 repo-root Markdown 連結均存在。這些是工程檢查，不是新的模型實驗或獨立事實裁定。

整合中已修正：未產生公開摘要前 verify 必須核對已接受評分與原始回覆；待完成評審的 request hash 必須匹配；失敗原文除了內容 hash，還須與收據同時存在，刪除原文也會失敗。重播另拒絕沒有分派的結果／原文、pending 或 accepted 之後的重複分派，以及沒有相應階段封存的 generation dispatch。新增／既有對應測試核對這些具體風險。

## 歷史相容性與公開範圍

從新 checkout 對舊 P3-01 私有封存執行 `benchmarks.verified_check_trial verify`，實際回傳 `integrity_verified=true`、`semantic_verified=false`。該命令重播已有結果，沒有新增模型工作或改寫舊分數。

本次變更不修改舊 P3 的封存程式／方法、既有研究程式或 production 預設。公開差異包含新研究模組、合成測試、方法／公式／引用／工程報告及接續狀態；不包含真實原始案例、來源片段、模型回覆、評審理由或私有映射。

GitHub checks、review、規則與 main/head 在實際 PR 合併前另行讀回；本文件的本機測試不等於遠端 CI 通過。合併狀態以 PR／main 的即時紀錄為準。
