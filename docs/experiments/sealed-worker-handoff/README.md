# P3-06：固定且可驗證的工作者請求交接

日期：2026-12-03（Asia/Taipei）。本輪完成一項 opt-in 工程修正：控制端為已登記的分派建立唯一工作包，讀取器核對外部 seal、原試驗及請求位元組後，才交付指定範圍的內容。指定包不存在或不符時直接拒絕，不尋找替代請求。

整合至 P3-05 合併版本後，**42 項聚焦測試通過**；分離工程覆核的九項合成檢查亦通過。本輪新增實驗啟動 **0**、Q／D／R 新分數 **0**。這不是 Hypogen 品質改善證據，也不改寫 [P3-05 的不完整結果](../v2-development-comparison/report.md)。

## 文件

- [設計與順序](plan.md)、[機器可讀協議](protocol.json)、[交付規則](worker-delivery.md)。
- [完整性公式](formulas.md)、[引用](references.md)。
- [結果與限制](report.md)、[實際驗證](validation.md)、[工程狀態](engineering-status.json)。
- [私有收據保存](persistence.json)、[第六輪紀錄](../autonomous-iteration/iterations/0006-sealed-worker-handoff.md)。
- [實作](../../../benchmarks/fresh_generation_handoff.py)、[測試](../../../tests/test_fresh_generation_handoff.py)。

下一個實跑須另行事前登記，凍結本 helper、交接模板、來源沿用及暴露狀態，再對兩臂與匿名評審使用同一機制。六案已暴露，仍只能作開發資料；不得恢復為未見確認案例。
