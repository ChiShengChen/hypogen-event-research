# 第 5 輪：v2 下的六案完整開發比較

日期：2026-12-03（Asia/Taipei）。起始 main：`4ad42fc9af631445fec5488d6ab916dde24c11e8`。

## 輸出前的工作決定

本節在本輪任何實驗生成或評審輸出前提交。P3-04 已合併共同合法行動契約，260 項工程測試通過；本輪不再修改實作或新增品質提示，直接量測既有 Hypogen 分支流程與強直接 Astra 在相同 v2 環境的 Q、D、R。

沿用原六案、16 個共同目標、Q 六案與 D 四案分母，資料／參照 bytes 不變。六案及 P3-03 原兩臂輸出已暴露，本輪明示為重用開發資料。原選樣的 output_blind 及排除快照只作歷史來源依據，另封存後續暴露清單；不能冒稱新確認集。

兩臂各三個全新 `gpt-6.2-astra` 工作者，再兩個全新匿名反序評審；全部 `fork_turns=none`，無 reasoning-effort override。只提供當前封存請求；生成不提供舊回答、分數、參照答案或適用性標籤，評審可依原引用規則使用匿名包內標示的參照。所有工作者都不能讀包外私有參照檔或方法映射。六生成＋兩評審用滿八次上限；任何失敗啟動使完整交付不可達，確認後停止新分派，已啟動者仍保存結果。無語義重抽、hash 修補或預算重置。

沿用原 ΔQ ≥ 0.5/12、ΔD ≥ 0.5/8、R 嚴格改善及全部逐案守門，新增 v2 全階段違規要求也必須通過。必需值缺失不刪案、不補零。兩輪相同模型評審不是獨立真值，provider 用量不明就保留 null。

完整計畫：[plan.md](../../v2-development-comparison/plan.md)、[protocol.json](../../v2-development-comparison/protocol.json)、[公式](../../v2-development-comparison/formulas.md)、[參考](../../v2-development-comparison/references.md)。原 P3-03 的兩次失敗與未完成結果維持原狀；本輪是否交付及效果須等實際結果後再記錄。
