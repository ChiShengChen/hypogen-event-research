# P2 文獻與證據邊界

P2 延續已核對的五組原始文獻，不把觀測契約或本輪工程上限冒充文獻定理。完整書目、原文連結及 DOI 保存在 [P1 references.md](../objective-selector/references.md)；全部原有公式見 [P1 formulas.md](../objective-selector/formulas.md)，本輪新增工程定義見 [P2 formulas.md](formulas.md)。

| 原始文獻 | 對本輪的相關性 | 不支持的主張 |
| --- | --- | --- |
| [Gneiting & Raftery，2007，Strictly Proper Scoring Rules](../objective-selector/references.md#r1-proper-scoring-rules) | 說明未來若有機率預測及可裁定結果，應用 proper scoring rule 評估 | F/U 評審分數是機率；本輪已做 Brier 校準或真實結果驗證 |
| [Rainforth et al.，2024，Modern Bayesian Experimental Design](../objective-selector/references.md#r2-bayesian-experimental-design) | 觀測、未知狀態、效用與更新需有明確模型；有助區分觀測契約與真正 EIG／VOI | 只寫 support／weaken／unknown 欄位就得到可靠資訊增益；本輪已驗證淨查證價值 |
| [Gao, Schulman & Hilton，2023，Reward Model Overoptimization](../objective-selector/references.md#r3-reward-model-overoptimization) | 提醒代理評分優化有偏離目標風險；支持保留直接修訂對照、獨立驗收、固定限制及負結果的動機 | 本契約、1.75 倍字數或某個分數門檻已被理論證明最優；模型評審等於真值 |
| [Zheng et al.，2023，Judging LLM-as-a-Judge](../objective-selector/references.md#r4-llm-as-a-judge) | 支持隱藏方法標籤、控制呈現、保留位置／篇幅與共享模型偏誤限制 | 同模型兩個 worker 是獨立人類專家；匿名一定不可辨識；評審一致代表正確 |
| [Carbonell & Goldstein，1998，MMR](../objective-selector/references.md#r5-mmr) | 僅為來源 P1 的相關性／去重背景；本輪沿用固定 P1 選中父候選 | 本輪新增了 MMR 演算法；有界修訂已提升真實機制多樣性 |

## 本專案自行提出的部分

本輪可編輯欄位、固定目標／期間、雜湊追溯、篇幅上限、三種觀測分支、支持範圍分類、F/U 主指標及配對聚合，都是可檢查的工程與評測設計。它們不因引用上述文獻而獲得語義正確、最佳效用或對 Astra 優越的保證。

P1 的 [實際觀察](../objective-selector/report.md)是挑選本輪診斷問題的來源；同時也造成已知的選案偏差。四個舊案例只能檢查有界修訂是否處理這些已知缺口；未見資料、真實查證、獨立裁定及完整成本仍待後續驗證。
