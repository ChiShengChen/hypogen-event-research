# P3-07 方法引用

本輪沒有新增理論性效果主張；採已合併且保留原文的研究、評分與交接方法。

1. [P3-06 設計](../sealed-worker-handoff/plan.md)、[協議](../sealed-worker-handoff/protocol.json)、[完整性公式](../sealed-worker-handoff/formulas.md)、[實作](../../../benchmarks/fresh_generation_handoff.py)：指定工作包、外部 seal、分派綁定、同 buffer 讀取及其非隔離限制。
2. [P3-05 實跑結果](../v2-development-comparison/report.md)、[公開執行摘要](../v2-development-comparison/execution-public.json)：保留兩次啟動、一接受、一失敗與不完整終止；不以本輪修正重算舊結果。
3. [P3-03 來源與暴露](../fresh-source-cohort/report.md)、[來源狀態](../fresh-source-cohort/source-readiness.json)：原六案、來源時間與語義範圍、歷史選樣及暴露限制。複製資料不構成新取得或獨立裁定。
4. [FG-1 至 FG-8](../fresh-generation-check/formulas.md)、[評審規準](../fresh-generation-check/review-rubric.md)、[原研究引用](../fresh-generation-check/references.md)：六軸品質、四軸深度、共同目標、固定分母與原有效果／守門。
5. [AC-1 至 AC-4](../action-contract/formulas.md)、[評審補充](../action-contract/review-rubric.md)：v2 逐案控制、違規成本與全階段守門。
6. [自主驗收](../autonomous-iteration/acceptance.md)、[每輪規約](../autonomous-iteration/runbook.md)：啟動預算、正式確認、成本可觀測性、公開範圍及合併條件。

私有原來源包 SHA-256：`742c078f2eef424327c64ae4c9f36b99039192050b7d2047d05ed4142e0569e3`。P3-05 不完整重播包 SHA-256：`6e9cd45259ab3a551da9eebfe61981fc2020bda5951dc60b01c7adfff5bae29c`。本輪另封存必要的原資料 bytes、歷史沿用與目前暴露；這些完整性 hash 不替代語義真值。
