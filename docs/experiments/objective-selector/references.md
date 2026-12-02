# 參考文獻與公式來源

本頁只列原始論文、作者／機構存放的原文或正式出版頁。文獻用於說明評分、實驗設計、去重及代理目標的理論與限制，不是 Hypogen 已改善的證據。本專案效果只能由獨立的執行與評測紀錄支持。

完整公式見 [formulas.md](formulas.md)，研究順序見 [plan.md](plan.md)。

## R1. Proper scoring rules

Gneiting, Tilmann, and Adrian E. Raftery. 2007. “Strictly Proper Scoring Rules, Prediction, and Estimation.” *Journal of the American Statistical Association* 102 (477): 359–378.

- [作者機構保存的論文 PDF](https://sites.stat.washington.edu/people/raftery/Research/PDF/Gneiting2007jasa.pdf)
- [DOI: 10.1198/016214506000001437](https://doi.org/10.1198/016214506000001437)
- [華盛頓大學修訂研究報告頁](https://stat.uw.edu/research/tech-reports/strictly-proper-scoring-rules-prediction-and-estimation-revised)

**支持的內容：**proper／strictly proper scoring rule 的定義，以及 Brier／quadratic score 等機率預測評分。對應公式 (12)；公式 (13) 是本專案把同一種損失用於查證前後對照的設計。

**不支持的推論：**把六軸評審分數解讀為假說為真的機率；把 Brier 分數當成研究新穎性；或由八案代理評分宣稱機率已校準。

## R2. Bayesian experimental design

Rainforth, Tom, Adam Foster, Desi R. Ivanova, and Freddie Bickford Smith. 2024. “Modern Bayesian Experimental Design.” *Statistical Science* 39 (1): 100–114.

- [作者 arXiv 原文 HTML，v2](https://arxiv.org/html/2302.14545v2)
- [arXiv 摘要與版本紀錄](https://arxiv.org/abs/2302.14545)
- [DOI: 10.1214/23-STS9150](https://doi.org/10.1214/23-STS9150)
- [牛津大學研究存放紀錄](https://ora.ox.ac.uk/objects/uuid%3A83680674-e825-4818-9375-77246727482a)

**支持的內容：**EIG 可表示成條件互資訊或預期 posterior-to-prior KL；Bayesian experimental design 需要觀測模型或聯合模擬程序，且可使用一般期望效用。論文也討論計算困難與模型錯置。對應公式 (6)–(8)；公式 (9)–(11) 是將一般期望效用框架具體用於本專案研究行動的寫法。

**不支持的推論：**用 LLM 未校準的自報機率算出的值就是可靠資訊增益；互相可並存的假說可直接當互斥類別；本輪已執行 EIG／VOI 或測得實際資訊增益。

## R3. Reward model overoptimization

Gao, Leo, John Schulman, and Jacob Hilton. 2023. “Scaling Laws for Reward Model Overoptimization.” In *Proceedings of the 40th International Conference on Machine Learning*, PMLR 202: 10835–10866.

- [正式出版頁](https://proceedings.mlr.press/v202/gao23h.html)
- [論文 PDF](https://proceedings.mlr.press/v202/gao23h/gao23h.pdf)
- [作者 arXiv 版本](https://arxiv.org/abs/2210.10760)

**支持的內容：**在該研究的合成 reward-model 設定下，強化代理 reward 可能造成 gold reward 表現退步；研究包含 reinforcement learning 與 best-of-n。這支持本專案將選擇評分與最終驗收分離、保留未見測試及控制優化程度的動機。

**不支持的推論：**任何特定 Hypogen 目標必然有效或必然被鑽漏洞；0.05 是最優卡片懲罰；模型評審可以取代真實結果。論文中的 gold reward model 也不能被改稱為對本專案的人類真值。

## R4. LLM-as-a-judge

Zheng, Lianmin, et al. 2023. “Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena.” *NeurIPS 2023 Datasets and Benchmarks Track*.

- [作者 arXiv 摘要與版本紀錄](https://arxiv.org/abs/2306.05685)
- [論文 PDF，v4](https://arxiv.org/pdf/2306.05685v4)

**支持的內容：**LLM 評審可作可擴展的人類偏好代理，但有位置、篇幅、推理等限制；文中也研究模型偏好自身輸出的可能偏誤。這支持匿名、順序控制、分開工作階段、保留分歧及人類覆核的需要。

**不支持的推論：**同模型的兩個工作階段是兩名獨立人類專家；其他任務上的評審一致性等於本研究的準確率；隱去臂名稱即可消除風格辨識或共享偏誤。

## R5. MMR

Carbonell, Jaime, and Jade Goldstein. 1998. “The Use of MMR, Diversity-Based Reranking for Reordering Documents and Producing Summaries.” In *Proceedings of the 21st Annual International ACM SIGIR Conference on Research and Development in Information Retrieval*, 335–336.

- [作者機構保存的論文 PDF](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf)
- [DOI: 10.1145/290941.291025](https://doi.org/10.1145/290941.291025)

**支持的內容：**在文件重排與摘要選擇中，同時考慮 query relevance 與資訊冗餘的設計思路。

**不支持的推論：**本專案的機制分組最大值目標就是原文 MMR；文本相似度等於因果機制等價；文件檢索中的效果可直接移植為假說品質改善。

## 本專案提案與文獻的邊界

| 公式或方法 | 出處／狀態 |
| --- | --- |
| 六軸等權代理分數與語義門檻，公式 (1)–(2) | 沿用本 repo 的品質 rubric 並顯式加入目標相關條件；工程定義，不是機率定理 |
| 分組最大效用減卡片負擔，公式 (3)–(4) | 本專案提案；R5 僅提供相關性與去重的背景 |
| Pareto 替代，公式 (5) | 本專案的多目標選擇提案；本輪非主策略 |
| EIG 與條件互資訊，公式 (6)–(8) | R2 的標準資訊設計框架；本輪未實作 |
| 研究行動 VOI 與 Bayes risk，公式 (9)–(11) | 依 R2 一般期望效用框架作本專案具體化；本輪未實作 |
| Brier loss，公式 (12) | R1；需預先定義的可裁定結果 |
| 查證前後 loss 改善，公式 (13) | 本專案對照設計；本輪未實作 |
| 相對 Astra 的 max-min 與同時不劣驗收，公式 (14)–(16) | 本專案提案；不以任何文獻冒充對 Hypogen 的效果保證 |
| Fallback 效用分解，公式 (17)–(18) | 混合策略的直接數學分解；本輪未實作 router |

本 repo 的原始背景：

- [2026-12-01 假說品質與下一問深度報告](../hypothesis-quality-depth/README.md)
- [原六軸／四軸 rubric](../hypothesis-quality-depth/rubric.md)
- [原 protocol](../hypothesis-quality-depth/protocol.md)
- [Decision audit 前後比較](../decision-audit-paired/README.md)

這些既有評測保留原分母、缺值、失敗與結論。新選擇目標只能以新實驗記錄驗證，不能修改歷史報告使新方法看起來更好。
