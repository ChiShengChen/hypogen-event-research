# P3-12：主張與證據義務替換政策

日期：2026-12-03（Asia/Taipei）。基於 P3-11 合併 `b5cd474285183ead6f09f390ea64d8c87babb2aa`。本工作單元只做可選政策的工程實作與必要驗證，沒有新模型比較或品質分數。

## 具體問題與介入假說

[P3-11 的可追溯診斷](../autonomous-iteration/iterations/0011-failure-attribution.md)指出兩個不同的失敗位置：兩個原始 stage-0 回答沒有初始假說，既有兩輪評審皆判為不必要棄答；另外，兩臂取得相同最終證據，Hypogen 仍有較多必需引用覆蓋缺口及既有來源範圍錯誤。引用 ID 缺少不單獨證明內容為假，零候選也不能直接證明某一段 suffix 的因果效果。

單一介入為 **constructive claim–evidence obligation policy**：以可被觀察推翻的有界主張作為生成單位，並在每次更新中交代支持、比較與範圍限制的證據。政策替換 Hypogen 三階段的舊提示組合；這是整體政策介入，沒有藉此分離起始建構和更新指引各自的效果。

作用機制是：當材料不足以預測結果時，仍檢查是否存在具決策價值且可否證的比較／範圍命題；取得資料後保留真正相關的來源角色，減少遺漏已取得證據或將有條件敘述寫成實績。這是未經新比較驗證的假說。一般資料需求、研究問題或研究計畫不能只改名稱就算有效假說；缺乏可用命題時仍可棄答。

## 工程範圍

- 明確選用 `claim_evidence_obligations_v1`，且要求 action contract v2；預設仍是 `original`。
- 以新模組提供 stage-aware 指令，替換 Hypogen 的 legacy tree/suggestion/suffix 組合；共用任務、證據、行動契約與 schema 不變。
- 使用既有 `hypotheses`、`task_findings`、`hypothesis_updates`、`gaps` 與 action 欄位；沒有新增自評欄位或模型修訂回合。
- 新政策與其方法檔加入專屬 seal inventory；既有政策的 inventory 不擴張。不同政策的 Hypogen 原始回答／歷史及帶政策 metadata 的試驗產物不能交叉接受；直接 Astra 的原始請求刻意保持相同，不宣稱可單靠相同 request hash 區分其政策來源。
- `result_nodes`、question gate、匿名評審投影、rubric 與 scorer 沿用。指令不是程式強制執行的證據帳本，也不是自然語言語義驗證器。

新政策只根據當時可見來源決定引用角色，不讀取 hidden reference、必要 gold evidence IDs、舊評審、未來證據或案例特定提示。更新不得無差別累加引用；合理保留未決、合理棄答與停止仍由既有契約處理。

## 修改前與修改後驗證

修改前已於 `822a5167fcb186efb8ffd34cbe9c60383c6a6ff0` 捕捉 original v1/v2 與 independent policy 的 synthetic request/event/replay/review fingerprints。該版本與本輪 base 的執行程式相同。baseline SHA-256：`fdd2138fa8c96390e3956a7a096c15d529f8244343bf610a06d2b4316fb9954e`；12 項基線斷言與 63 份來源／方法／測試檔 hash 穩定性已核對。這不是模型品質實驗。

必要工程驗證包括政策嚴格路由、三階段替換、完整 Direct Astra request bytes 相容、舊指紋不變、跨政策拒絕、seal 篡改拒絕、匿名投影不洩漏政策、完整三階段／兩評審 synthetic fixture，以及既有空候選、候選不可晚加、行動與可見證據守門。完整歷史 trial 仍應在原凍結 checkout 重播；不放寬 source-file hash 檢查讓新程式冒充舊版。

## 預算、失敗與後續

本單元新增實驗 worker、語義評分、新開發案例與付費模型呼叫皆為零。測試 fixture 是程式驗證，不是 Astra 回答或品質分數。任何相容、封存或守門退步均須修正後才可合併；不可用較好的語義結果抵換工程破壞。

新品質比較須另行固定新來源框、全部暴露排除、最多六案及實際適用性；目前來源路徑要求六案，不得因上限寫六就悄悄縮成四或五。比較前再固定強直接 Astra、兩臂各三階段、兩份匿名評審及共八次啟動（零 spare），沿用 Q/D raw +0.5、嚴格 ΔR>0 與全部逐案守門。既有全部案例只屬開發，沒有新確認試驗；連續完整未改善計數保持五。
