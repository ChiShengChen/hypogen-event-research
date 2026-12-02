# P3-03 驗證紀錄

日期：2026-12-03（Asia/Taipei）。

## 本輪實際完成

- 官方索引原始位元組、240 筆固定前綴與三份完整篩選表的身分／排序相符。
- 239 份成功取得的主文件及取得收據保留 hash；HTTP 403 的一份明示未讀。
- 舊資料暴露 v1／v2 的依賴 hash 相符，實際時序限制保留。
- 分離的來源覆核檢查 92 個檔案 hash／閱讀範圍；最終六案、前段排除及五組重複事件均有依據。
- 六案共 17 份 evidence receipt 通過摘錄 hash、日期、canonical 初始來源與案例 note 綁定。
- `validate_dataset`、`validate_selection` 及 `reference_reachability` 通過；Q 六案、D 四案，全部必要參照在兩次行動內可達。
- 原有 45 個實作／方法檔未修改；試驗與 stage-0 請求在兩個分派前封存。
- 工程覆核確認兩臂共享 context、schema 與 bounds；生成請求未暴露私有參照、case notes 或適用標籤。
- 兩份實際原始回答均因未提供的 wait 選項而被拒收；原文、hash、分派及失敗收據完整，沒有接受的回答、評審或品質分數。
- `python -m benchmarks.fresh_generation_trial verify --out <private-trial>` 回傳 `integrity_verified=true`、`delivery_complete=false`、`pending_worker_records=0`、`semantic_verified=false`。

本輪沒有變更執行器程式，因此未為低影響文件改動重跑上一輪 173 個測試，也沒有把該歷史數字報成本輪新增測試。本輪驗證針對新資料、選案、封存與實際失敗履歷；完整性通過不代表來源語義真值或模型品質勝出。

另外完成 29 項獨立工程核對，九份當時公開稿件的 1,106 個私有內容標記掃描無命中，34 個相對連結可解析。私有封存新增兩份最終覆核收據後重建為 566 個 payload 檔案；ZIP CRC、hash、完整成員集合及解壓後原版履歷重播均通過。七項封存狀態檢查維持「未完成不可標 final」限制。實際保存成功及最終 hash 見[持久化收據](persistence.json)。完整第三方來源需另重取；離線重播已有的實驗履歷只使用封存資料及凍結 Git commit，不需新模型推論。
