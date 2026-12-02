# P3 方法、公式與原始來源

本輪效果只由封存執行與評估資料支持。下列文獻說明研究設計及代理評審的背景，沒有任何一篇證明這個 Hypogen 適配流程會優於 Astra。

## 專案內直接依據

| 來源 | 用途及限制 |
| --- | --- |
| [E3 執行器](../../../benchmarks/hypothesis_evidence_e3.py) | 復用 `Case`、`Replay`、兩次行動、wait／stop／收據與機械 score；ID／status 匹配不是語義支持證明 |
| [E3 原模型比較](../../../benchmarks/hypothesis_evidence_e3_live.py)及[報告](../hypothesis-improvement/e3-voc-pilot/e3-voc-report.md) | Q1／Q2 在六個合成案均 6/6；共享提示含 VOC estimates，所以另立乾淨 direct-Astra 控制 |
| [Hypogen 下一問 schema／驗證](../../../research_app/hypothesis_questions.py)與[現有提示](../../../research_app/hypothesis_tree.py) | 本輪適配 `QuestionDraft`、`SUGGESTION_PROMPT` 及 `verify_question`；此模組比較不等於完整產品評估 |
| [假說與問題深度 rubric](../hypothesis-quality-depth/rubric.md) | 沿用第一問四軸 0–2 的語義錨點；本輪沒有新假說生成或全 Q 品質評估 |
| [P2b 結果](../goal-completeness/report.md) | 目標處理、可用性、可否證性不能互相替代；查核只留附件及循環條件等診斷為動機，非 P3 成功證據 |
| [自主驗收規約](../autonomous-iteration/acceptance.md) | 正式成功需要新確認資料、有效推論、獨立來源裁定及實際資源記錄；本開發先導不滿足該完整條件 |

## R1. 模型評審的限制

Zheng, Lianmin, et al. 2023. “Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena.” *NeurIPS 2023 Datasets and Benchmarks Track*.

- [作者原文與版本紀錄](https://arxiv.org/abs/2306.05685)
- [論文 v4](https://arxiv.org/pdf/2306.05685v4)

論文討論位置、篇幅、自我偏好及推理等限制。本輪據此採匿名、反向順序、新上下文及保留分歧，但這些措施不保證消除偏誤；論文在其他任務的人類一致率不能套用成 P3 準確率。兩個 Astra 評審不構成獨立人類裁定。

## R2. 代理目標過度優化

Gao, Leo, John Schulman, and Jacob Hilton. 2023. “Scaling Laws for Reward Model Overoptimization.” *Proceedings of ICML*, PMLR 202:10835–10866.

- [正式出版頁](https://proceedings.mlr.press/v202/gao23h.html)
- [論文 PDF](https://proceedings.mlr.press/v202/gao23h/gao23h.pdf)

該文在合成 reward-model 設定研究代理優化與 gold-model 表現的落差。它提供保留強對照、完整負結果與未見確認的設計動機；不證明 P3 的門檻最優，也不表示 P3 的模型評審就是人類真值。

## R3. 實驗設計與真正資訊價值

Rainforth, Tom, Adam Foster, Desi R. Ivanova, and Freddie Bickford Smith. 2024. “Modern Bayesian Experimental Design.” *Statistical Science* 39(1):100–114.

- [作者原文與版本紀錄](https://arxiv.org/abs/2302.14545)
- [正式 DOI](https://doi.org/10.1214/23-STS9150)

Bayesian experimental design 為依模型與效用選擇觀測提供框架，並面臨計算及模型設定問題。本輪只量實際取得資料後的固定任務完成與問題內容代理分數，沒有建可信的聯合觀測分布，也沒有計算 EIG 或 VOI；不能將較多欄位或 LLM 自報價值當成資訊增益。

## R4. 未執行的機率評分方向

Gneiting, Tilmann, and Adrian E. Raftery. 2007. “Strictly Proper Scoring Rules, Prediction, and Estimation.” *JASA* 102(477):359–378.

- [作者機構論文](https://sites.stat.washington.edu/people/raftery/Research/PDF/Gneiting2007jasa.pdf)
- [DOI](https://doi.org/10.1198/016214506000001437)
- [先前核對及支持邊界](../objective-selector/references.md#r1-proper-scoring-rules)

只有先定義可裁定結果及機率預測，才適合另評 proper score。本輪 supported／ruled_out／unresolved 不是機率，四軸 D 亦不是概率；沒有 Brier 校準或成本校準結果。

R1–R3 的原始頁於 2026-12-03 重新開啟核對；R4 沿用 P1 已核對書目，本輪未使用其公式。[P3 六式](formulas.md)是本專案的環境／完整性／代理完成／描述性守門定義，並非由這些文獻推出的品質保證。原始案例的來源 URL、發布與取得時間及 excerpt hash 隨私有資料封存，不能用本頁理論引用取代實際案例證據。
