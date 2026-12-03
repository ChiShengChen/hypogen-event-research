# P3-08 工程驗證與保存

日期：2026-12-03（Asia/Taipei）。以下均為實際離線工程檢查，沒有新的模型品質評分。

## 已執行的測試

控制端將下列六個相關套件的 combined stdout／stderr 直接寫入檔案，執行回傳 0：

```bash
python -m pytest -q \
  tests/test_fresh_generation_core.py \
  tests/test_fresh_generation_review.py \
  tests/test_fresh_generation_trial.py \
  tests/test_fresh_generation_action_trial.py \
  tests/test_fresh_generation_handoff.py \
  tests/test_fresh_generation_policy.py
```

**263 passed、零 failed／errors、1 個第三方 deprecation warning。** pytest 報告時間 74.81 秒，控制端經過時間 75.1993 秒。測試前後比對 63 份來源、方法與測試檔，全部相同。combined stdout SHA-256：`51e2ef612bc7e56a0b41b0f599c8f1e98b0364da2cf5a7e435d6fdaab106a774`；執行收據 SHA-256：`26729f00cff83d7ea58ec694af600cb40945ff126891745419c8c7b9a678bccf`。

新政策測試另有 52 passed 的聚焦執行，包含在上述 263 項內。第一次開發測試的 30 passed／22 setup errors 是夾具順序錯誤，修正後通過；初次僅保留遭截斷工具輸出的節錄，最後聚焦 stdout 由實際工具輸出片段重建，均未冒稱原始磁碟 log。整合執行則保留直接捕捉的原始 stdout。聚焦收據 SHA-256：`9e60660abb023526fb562653e682f961f283f6b7e132372d4fe28cd06f95f07d`。

執行環境版本與原始命令記於機器可讀狀態。合成 fixture 可以在尚未提交的工作樹測試；本次來源身分由基底 commit 加上實際測試前後 SHA-256 綁定，沒有宣稱當時的 Git HEAD 已包含修改。

## 分離工程審查

另一名工作者檢查四份實作檔、新測試與五份方法，沒有阻擋項目；八項有限合成探測全部回傳成功：直接 Astra 三階段 bytes 相同、相同內容的匿名封包相同、移除 replay／event 政策遭拒、重封 stage／evaluation 降級遭拒、修改 dispatch 後 handoff 拒讀且不新增範圍收據、失敗收據政策保留與降級拒絕、政策原文與方法變動遭拒。

審查收據 SHA-256：`567a38e2a2426affb15f873e4729b2438b83605ca9f6530f112628f65f1153bf`。確切探測程式、stdout、呼叫與結果收據已保存；臨時合成 trial、程式副本及一張 helper 讀取收據未保留，明示 `original_fixture_traces_retained=false`。七份合成分派帳本不是真實工作者啟動；實際 spawn 為零。

## 工程封存

`Hypogen_P308_independent_antecedent_engineering_20261203.zip` 已建立、驗證並保存成功：**30,350 bytes、16 份 payload、17 個 ZIP 成員**。SHA-256：`8ac17702224d114327e5865eaf0f367af5b4f4f74f380172dcd571f874a689ed`。

驗證檢查 CRC、manifest、收據關聯、十五份 closeout artifact hashes 及 63 份測試來源綁定。沒有重跑測試、原生歷史試驗或模型。Git 已保存的程式／測試／公開文件不重複收入；保存收據、最終公開範圍審查、排程恢復與 GitHub 讀回是在封存後另行記錄。保存明細見 [persistence.json](persistence.json)。

## 能得出的結論

這些檢查支持工程相容性、單一介入與完整性邊界；它們不驗證自然語言條件是否真的獨立，也不產生新的 Q／D／R 分數。原有所有品質門檻與失敗紀錄保留。實際 provider snapshot、tokens、calls、費用與推論延遲仍未知，不能以測試數或工作者數替代。

本機測試與分離審查不等於 GitHub CI。遠端 checks、reviews、head／base、diff 與合併結果須另行讀回；本輪沒有 production 預設變更或部署。
