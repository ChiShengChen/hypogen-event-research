# P3-12：主張與證據義務政策

**可選政策已實作；411 項整合測試與分離程式／方法覆核通過，品質效果尚未量測。** 新政策在 Hypogen 三個階段替換舊提示組合，以可否證命題及相關可見證據指導生成與更新。它是生成指引，沒有程式強制證據帳本或語義驗證器。

## 使用方式

在既有 prepare 命令明示加入：

```text
--action-contract-version 2 --generation-policy claim_evidence_obligations_v1
```

省略政策選項仍使用 `original`；先前 `independent_antecedents_v1` 也保持相容。新政策配 v1、null、布林或未知值會拒絕。續跑遵循最初封存政策，沒有中途切換選項。這是 opt-in 研究工具，production 預設沒有改變。

| 入口 | 內容 |
| --- | --- |
| [計畫](plan.md)、[協議](protocol.json) | 介入假說、工程預算與後續比較要求 |
| [政策原文](policy.md)、[公式](formulas.md)、[引用](references.md) | 確切指令、設計意圖、工程不變量與原驗收來源 |
| [實作報告](report.md)、[驗證](validation.md) | 行為、實際測試、已修正測試問題與證據邊界 |
| [工程狀態](engineering-status.json)、[保存紀錄](persistence.json) | 機器可讀結果、hash 與實際封存讀回 |

最新模型品質證據仍是 [P3-10](../independent-antecedent-comparison/report.md) 的失敗結果。後續需先完成新的固定來源框與案例，再另外封存公平對照；本輪不把 synthetic fixtures 算成 Astra 跑分，連續完整未改善計數保持五。
