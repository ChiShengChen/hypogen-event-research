# 第 6 輪：P3-06 固定請求交接

日期：2026-12-03（Asia/Taipei）。基底 main：`a0515dcd4472083b64d3b8b430e4521555c26427`，已合併 P3-05 PR [#16](https://github.com/ChiShengChen/hypogen-event-research/pull/16)。這是工程設計與實作紀錄，不是新模型比較的事前登記。

## 問題與介入

P3-05 的直接 Astra 工作者回報錯選歷史請求，指定回覆未產生。兩次啟動僅一份接受，完整交付最低九次超過八次上限，該輪已終止。本輪唯一介入是 opt-in 的分派綁定交接：控制端建立固定 job、工作者提供外部 seal 讀指定包、錯包／舊包／跨試驗／竄改／symlink 拒絕，不搜尋替代路徑。

## 完成與驗證

新增 [helper](../../../../benchmarks/fresh_generation_handoff.py)及 [42 項測試](../../../../tests/test_fresh_generation_handoff.py)。整合後聚焦套件 42 passed、0 failed；分離工程覆核九項合成檢查通過。原生成、來源、行動、評審及試驗 runner 保持不變。詳見 [方法](../../sealed-worker-handoff/plan.md)、[公式](../../sealed-worker-handoff/formulas.md)、[結果](../../sealed-worker-handoff/report.md)、[驗證](../../sealed-worker-handoff/validation.md)。

本輪新實驗啟動 0、評審 0、重試 0、Q／D／R 新分數 0。P3-03 與 P3-05 的失敗不變；最近完整比較仍是 P3-01，連續完整未改善三次、正式確認零次、成功旗標 false。

## 限制與下一步

讀取收據只證明 helper 準備的內容範圍，不證明模型注意力、傳輸完成、整包閱讀、檔案系統隔離或獨立語義真值。未來 P3-07 先另行封存本 helper、共同交付模板、原六案及當前暴露，再於八次總啟動內完成六份生成與兩份匿名評審。原有品質／深度／共同任務門檻維持；已暴露六案仍只作開發資料。

公開保存程式、方法、公式、引用、衍生工程結果及雜湊，私有工程收據另行封存。本次直接接續不代表背景排程已恢復。
