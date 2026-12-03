# P3-06 工程依據與支持範圍

查閱日期：2026-12-03（Asia/Taipei）。本輪只引用實際查閱的專案原始紀錄與程式；沒有新增、未查證的外部文獻。SH-1 至 SH-6 是本專案工程定義，沒有外部文獻可據此證明 Hypogen 相對 Astra 的改善幅度。

| 依據 | 本輪使用的事實或契約 | 不支持的推論 |
| --- | --- | --- |
| [P3-05 實跑報告](../v2-development-comparison/report.md)與[公開執行狀態](../v2-development-comparison/execution-public.json) | worker 自述選到歷史 request、當輪缺件、兩次啟動後完整設計需至少九次；原試驗保持不完整 | 沒有獨立檔案存取軌跡，不能把自述稱為已觀測的完整讀檔紀錄；沒有 Q／D／R 改善估計 |
| [P3-05 舊交付模板](../v2-development-comparison/worker-delivery.md)與[原協議](../v2-development-comparison/protocol.json) | 當時已交付精確 request 路徑、限制包外讀取、規定一次 JSON 輸出及八次總上限；這次新增可驗證的精確 job reader | 舊模板不能證明 worker 遵從；工程修正不能補寫舊試驗或重置暴露 |
| [P3-04 方法](../action-contract/plan.md)、[協議](../action-contract/protocol.json)與[公式](../action-contract/formulas.md) | 明確 v2、逐案 invalid_action、原始提議保留、違規成本及全階段守門 | 交付 helper 不修改 v1／v2 行動處理，也不把交付成功當作行動或語義正確 |
| [原生 trial runner](../../../benchmarks/fresh_generation_trial.py) | `verify`、`_pending`、`register_dispatch`、stage／evaluation seals、原始 UTF-8 ingest、八次上限與失敗帳本 | 完整性 verifier 不等同獨立來源真值，且沒有自動封存此次新增 docs／template |
| [原生生成核心](../../../benchmarks/fresh_generation_core.py)及[評審核心](../../../benchmarks/fresh_generation_review.py) | 原 request、可見證據、候選／行動／盲評與既有分數語義；P3-06 不修改這些檔案 | 不能利用新的讀取收據重定義假說品質、問題深度或共同任務分母 |
| [JSON／時間原生 helper](../../../benchmarks/verified_check_core.py)及[canonical／hash 原始實作](../../../benchmarks/objective_selector_trial.py) | 嚴格物件解析、拒絕重複鍵／非有限值、具時區時間，以及原 native canonical SHA-256 | hash 相等不是真實性、身份驗證簽章或模型注意力的證明 |
| [P3-06 helper](../../../benchmarks/fresh_generation_handoff.py) | literal path、外部 seal、完整 native verify、manifest 綁定、獨占 job／receipt、同一 buffer range、固定 response path、安全 CLI 錯誤 | 不是 OS sandbox、包外讀取監控、傳輸完成證明或敵對並行改檔安全機制 |
| [P3-06 focused tests](../../../tests/test_fresh_generation_handoff.py)及其[合成 fixture 來源](../../../tests/test_fresh_generation_action_trial.py) | 42 個虛構工程測試，包含正常生成／評審與錯包、篡改、symlink、stale job、raw bytes 的具體邊界 | 合成測試不是 live 比較、模型成功率估計或 42 個獨立研究案例 |
| [FG-1 至 FG-8](../fresh-generation-check/formulas.md)、[P3-05 分母與門檻](../v2-development-comparison/formulas.md) | 原 Q／D／R、NA、固定案例等權、逐案守門及兩輪分別通過 | 不能因工程修正降低主要效果界線、刪除缺件或只挑有利評審 |
| [自主驗收規約](../autonomous-iteration/acceptance.md)及[runbook](../autonomous-iteration/runbook.md) | 已暴露資料角色、資源／失敗入帳、正式確認與獨立裁定的要求 | 新上下文評審、工程測試與功能完整都不能取代正式確認 |

獨立工程 probe 的原 inline script 與工具 stdout 已從當時 transcript 另行保存，報告 9 個檢查通過、0 模型呼叫、0 live 啟動；它是輔助工程證據。原 temporary trial 及各張 sealed range receipt 已被正常清除，沒有保留完整原始 receipt archive。原 focused pytest stdout 亦以工具 transcript 片段保存，與之後控制端另行捕獲的整合版執行紀錄分開，不倒填成原始落盤日誌。
