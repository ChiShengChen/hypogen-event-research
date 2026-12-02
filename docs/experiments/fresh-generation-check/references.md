# P3-02 依據、原始文獻與支持邊界

本工作單元建立新生成與查證的整合測量，尚無新模型結果。下列來源不證明 Hypogen 會勝過 Astra；八個公式是本專案的定義與工程偏好。

## 專案內直接依據

| 來源 | 用途與界線 |
| --- | --- |
| [P3-01 報告](../verified-check-value/report.md) | 完成率持平、行動相同與固定主張的測量缺口；不是 P3-02 改善證據 |
| [第 1 輪方向檢討](../autonomous-iteration/iterations/0001-verified-check-value.md) | 接續新假說生成、固定任務參照及完整分母的理由 |
| [分支生成與提示](../../../research_app/hypothesis_tree.py) | 沿用 TREE_PROMPT、分支發布與下一問規則；適配不等於完整 production V12 |
| [情境假說 schema](../../../research_app/scenario_research.py) | 六軸評審的實際候選內容；欄位存在不證明內容正確 |
| [下一問 schema／驗證](../../../research_app/hypothesis_questions.py) | 共同 QuestionDraft 與 H 原有驗證；不是語義真值檢查 |
| [E3 執行器](../../../benchmarks/hypothesis_evidence_e3.py) | 復用兩步時間、行動與收據；只在共同 task targets 上作機械匹配 |
| [既有 Q／D rubric](../hypothesis-quality-depth/rubric.md) | 六軸、四軸、零候選與 stop 語義錨點；舊案例與舊分母不移植為新結果 |
| [自主驗收](../autonomous-iteration/acceptance.md) | 正式效果界線、確認與資源要求；本輪描述性 pilot 不能替代 |

## R1. 模型評審

Zheng, Lianmin, et al. 2023. “Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena.” NeurIPS 2023 Datasets and Benchmarks Track.

- [作者原文及版本紀錄](https://arxiv.org/abs/2306.05685)
- [固定 v4](https://arxiv.org/abs/2306.05685v4)

原文分析位置、篇幅、自我偏好及推理限制。本輪採新上下文、匿名、反向順序與保留分歧，仍不能宣稱消除偏誤或取得獨立人類真值。該文其他任務的一致率不可套成本試驗準確率。

## R2. 代理目標過度優化

Gao, Leo, John Schulman, and Jacob Hilton. 2023. “Scaling Laws for Reward Model Overoptimization.” Proceedings of ICML, PMLR 202:10835–10866.

- [原始出版頁](https://proceedings.mlr.press/v202/gao23h.html)
- [作者論文](https://proceedings.mlr.press/v202/gao23h/gao23h.pdf)

研究使用合成 gold／proxy reward-model 設定觀察代理優化與 gold 表現的落差。本輪由此保留完整負結果、強對照、固定分母與獨立確認要求；文獻不保證此處的 Q／D、守門或 +0.5 界線最優。

## R3. 真正的觀測價值

Rainforth, Tom, Adam Foster, Desi R. Ivanova, and Freddie Bickford Smith. 2024. “Modern Bayesian Experimental Design.” Statistical Science 39(1):100–114.

- [作者原文及版本紀錄](https://arxiv.org/abs/2302.14545)
- [正式 DOI](https://doi.org/10.1214/23-STS915)
- [出版者原始期刊，論文自頁 100 起](https://www.imstat.org/publications/sts/sts_39_1/sts_39_1.pdf)

Bayesian experimental design 提供依模型與效用選擇實驗的框架，也有模型與計算挑戰。P3-02 沒有可信的完整觀測分布、效用或機率預測，故不把 D 或共同任務完成率稱為 EIG、VOI、Bayes risk 或 Brier 校準。

本輪由出版者及作者機構的索引資料核對 DOI 為 `23-STS915`；舊 P3 參考頁的連結多了一個尾端 `0`。作者 arXiv 頁已直接開啟，但工具未能直接載入 DOI 頁及整期期刊 PDF，這裡不宣稱已通讀該 PDF。舊封存檔案保持不變，這項書目更正不修改其公式或實驗結果。

## S1. SEC 索引作為可重建來源框架

- [SEC：Accessing EDGAR Data](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
- [2025 Q1 官方索引目錄](https://www.sec.gov/Archives/edgar/full-index/2025/QTR1/)
- [master.idx](https://www.sec.gov/Archives/edgar/full-index/2025/QTR1/master.idx)

官方說明列出索引的公司名、表格類型、CIK、申報日與檔案路徑，並指出索引可能因後續更正而重建。因此本試驗另外保存實際取得的索引快照與 hash，不能只記網址後假定永遠相同。2025 Q1、Form 8-K、固定前綴及三類任務配額是本專案的開發選擇，不是 SEC 的代表性抽樣建議。詳見 [source-selection.md](source-selection.md)。

以上 R1–R3 原始頁及 S1 官方說明／季度目錄於 2026-12-03 重新開啟核對。沒有下載或篩完實際索引，也沒有在本文件捏造六個合格案例。理論書目不能替代每個實際案例的原始來源收據與參照裁定。
