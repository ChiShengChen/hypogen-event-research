# P3-04 工程與評估參考

查閱日期：2026-12-03（Asia/Taipei）。AC-1 至 AC-4 是本專案的工程／測量定義，以下資料支持實作機制或延續的評估界線，沒有提供 Hypogen 改善幅度的外部證明。

1. [P3-03 實跑報告](../fresh-source-cohort/report.md)與[機器可讀檢查點](../fresh-source-cohort/execution-public.json)：這次介入的直接依據。兩份真實回答因未提供的 wait 選項被拒收；原試驗未完成、無 Q／D／R 效果值。
2. [JSON Schema — Conditional schema validation](https://json-schema.org/understanding-json-schema/reference/conditionals)：`if`／`then`／`else` 可根據同一 instance 的欄位值套用不同約束。本輪用 case ID 及 action 條件描述對應選單，不將陣列順序當作案例身分。
3. [JSON Schema — Enumerated values](https://json-schema.org/understanding-json-schema/reference/enum)：`enum` 限制值集合。本輪用於當下合法 action 與 check ID；沒有可用值時不產生非法的空 enum，而由其他有效 schema 約束禁止該分支。
4. [Pydantic — JSON Schema](https://pydantic.dev/docs/validation/latest/concepts/json_schema/)：說明從模型產生與調整 JSON Schema 的機制。本輪保留既有 Pydantic 基礎結構驗證，另由環境處理可辨識的行動違規。schema 描述本身不等同 provider 已強制限制模型輸出。
5. [既有 FG-1 至 FG-8](../fresh-generation-check/formulas.md)、[評審規準](../fresh-generation-check/review-rubric.md)及[研究參考與限制](../fresh-generation-check/references.md)：固定分母、全階段錯誤、來源時間與模型評審非獨立真值的要求繼續適用。
6. [自主驗收規約](../autonomous-iteration/acceptance.md)：工程完整性與開發點分數不能替代未見資料、獨立裁定、有效統計及可比資源。沒有因這次修正放寬正式成功條件。
