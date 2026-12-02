# P2b 文獻、設計動機與證據邊界

本輪沿用已核對的五組原始文獻；完整書目、原文及 DOI 見 [P1 references.md](../objective-selector/references.md)。新介入的具體動機來自 [P2 負結果與事後診斷](../observation-contract/report.md)，不是任一文獻已證明「目標檢查」有效。

| 原始文獻 | 對 P2b 的用途 | 不能據此宣稱 |
| --- | --- | --- |
| [Gneiting & Raftery，2007，Strictly Proper Scoring Rules](../objective-selector/references.md#r1-proper-scoring-rules) | 保留未來機率預測及可裁定結果的 proper scoring 評估方向 | 本輪 goal_coverage、F 或 U 是機率；已做 Brier 校準或真實結果驗證 |
| [Rainforth et al.，2024，Modern Bayesian Experimental Design](../objective-selector/references.md#r2-bayesian-experimental-design) | 區分可追溯的待查問題與真正以觀測模型／效用定義的 EIG、VOI | 列出目標及下一步就得到可靠資訊增益；本輪已測查證價值 |
| [Gao, Schulman & Hilton，2023，Reward Model Overoptimization](../objective-selector/references.md#r3-reward-model-overoptimization) | 保留合理控制組、共同主要指標、錯誤守門及負結果，避免只優化單一代理分數的設計動機 | 這套守門已被證明最優；所有代理分數增加都等於真實研究品質增加 |
| [Zheng et al.，2023，Judging LLM-as-a-Judge](../objective-selector/references.md#r4-llm-as-a-judge) | 支持匿名呈現、順序控制、分開工作階段及保留模型評審限制的需要 | 兩輪同模型等於獨立人類裁定；匿名或一致分數可排除共同偏誤 |
| [Carbonell & Goldstein，1998，MMR](../objective-selector/references.md#r5-mmr) | 僅為來源 P1 候選選擇中相關性／去重的背景；本輪保留固定選中父候選 | P2b 新增了 MMR；目標片段涵蓋等於機制多樣性或新穎性 |

## 本專案自行提出的部分

人工原題片段、共同 goal_spec、前後處理自述、逐字 card 引述、0–2 目標處理量尺、共同主要指標及 P2b-5 的描述性守門，都是本專案的工程與評測選擇。[P2b 六式](formulas.md)將其明確化，但不把它們包裝成文獻定理。原 [P1 十八式](../objective-selector/formulas.md)與 [P2 七式](../observation-contract/formulas.md)仍各自保留適用範圍。

人工拆題只有可追溯性檢查，沒有自動語義完整性保證；作者的 goal_check 與模型評審也不是外部真值。已知四案上反覆發展方法可能適配開發材料，後續仍需未見資料、真實查證、較獨立裁定與完整成本記錄。本輪任何效果只能由封存執行及評分資料支持，不能借文獻聲望替代對照結果。
