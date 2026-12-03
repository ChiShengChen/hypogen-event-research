# P3-08 依據與版本追溯

本輪是一項由專案已觀察失敗提出的生成政策介入，沒有宣稱新定理、已量測的因果效果或文獻保證。本輪新增的 IA-1 是示意循環條件的邏輯恆真式；IA-2／IA-3 是本程式應滿足的不變量，IA-4 沿用既有驗收。原品質指標的外部文獻仍由下列方法文件提供，不以本輪工程測試代替它們的實證適用性。

| 依據 | 支持範圍 |
| --- | --- |
| [P3-07 報告](../sealed-handoff-comparison/report.md)與[完整衍生結果](../sealed-handoff-comparison/execution-public.json) | 兩輪 Q／D／R、A 軸、循環條件旗標、逐案守門及樣本天花板 |
| [P3-07 事前公式](../sealed-handoff-comparison/formulas.md)、[引用](../sealed-handoff-comparison/references.md) | 保持原主要量、固定分母、勝出門檻與同模型評審限制 |
| [FG 公式](../fresh-generation-check/formulas.md)、[review rubric](../fresh-generation-check/review-rubric.md)、[FG 引用](../fresh-generation-check/references.md) | 初始全候選品質、第一問深度、共同目標和循環條件裁量 |
| [AC 公式](../action-contract/formulas.md) | 逐案合法行動及違規代價，與生成政策分開 |
| [P2 報告](../observation-contract/report.md)、[P2b 報告](../goal-completeness/report.md) | 增加契約或自查內容不保證改善；選擇單一可辨識介入的專案經驗 |
| [自主驗收](../autonomous-iteration/acceptance.md)、[runbook](../autonomous-iteration/runbook.md) | 保留負結果、策略檢討、獨立裁定與未見確認要求 |
| [hypothesis_tree.py](../../../research_app/hypothesis_tree.py)、[fresh_generation_core.py](../../../benchmarks/fresh_generation_core.py) | 原生成指引、既有 schema／gate 與 Hypogen stage 0 的介入位置 |
| [fresh_generation_trial.py](../../../benchmarks/fresh_generation_trial.py)、[fresh_generation_review.py](../../../benchmarks/fresh_generation_review.py)、[handoff](../../../benchmarks/fresh_generation_handoff.py) | 版本封存、續跑、匿名重建及工作包完整性 |

所有 P3-07 原始候選與逐條評審理由仍在該輪私有封存；本公開目錄只保留可公開的方法與衍生診斷。歷史實驗應使用其原封存 commit 重播，不以本輪修改過的檔案取代當時版本。
