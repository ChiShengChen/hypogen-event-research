# P3-08 獨立前提生成政策

**可選政策已實作，263 項整合測試與八項分離合成探測通過；新的品質效果尚未量測。** 本輪為工程單元，實驗工作者啟動零。最新品質證據仍是 [P3-07](../sealed-handoff-comparison/report.md) 的共同門檻失敗，連續完整未改善計數保持四。

政策僅在 Hypogen 初始生成指令末尾附加一段文字，要求把可獨立觀察的前提與預測結果分開。使用原有欄位，不增加模型回合，也不自動刪除或修補候選。直接 Astra 的完整請求、原有 schema、預算、評分與舊版預設維持相容。

| 入口 | 內容 |
| --- | --- |
| [計畫](plan.md)、[協議](protocol.json) | 具體失敗、單一介入、工程預算與後續實驗限制 |
| [政策原文](policy.md)、[公式](formulas.md)、[引用](references.md) | 凍結文字、程式不變量與沿用的品質門檻 |
| [實作報告](report.md)、[驗證](validation.md) | 行為變化、實際測試、分離審查及證據界線 |
| [工程狀態](engineering-status.json)、[保存紀錄](persistence.json) | 機器可讀的來源雜湊、實際測試與保存結果 |

## 使用方式

既有 `benchmarks.fresh_generation_trial prepare` 命令可明示加上：

```text
--action-contract-version 2 --generation-policy independent_antecedents_v1
```

其他 dataset／selection／index／exclusion 引數仍按原方法提供。省略新選項時使用 `original`，既有 v1／v2 預設行為保留；實驗政策配 v1、未知名稱或明示 null 都拒絕。續跑只採最初封存政策，沒有中途覆寫選項。正式使用前應另行發布品質比較協議與資料封存；此工程合併不構成 production promotion。
