# P3-12：依據與版本追溯

這項政策來自專案可追溯的失敗診斷，尚無新品質效果或文獻保證。CE-1 的反例／恆真式是基本命題邏輯；CE-2 是本專案的概念設計；CE-3／CE-4 是本程式的工程契約；CE-5 沿用原比較。沒有把提示文字寫成已成立的科學定理。

| 依據 | 支持的內容與限制 |
| --- | --- |
| [P3-11 診斷與方向](../autonomous-iteration/iterations/0011-failure-attribution.md)、[保存紀錄](../autonomous-iteration/iterations/0011-failure-attribution-persistence.json) | 原始空候選、取得後的引用覆蓋／範圍缺口、重建與分離覆核；沒有 isolated suffix 因果估計 |
| [P3-10 報告](../independent-antecedent-comparison/report.md)、[完整衍生數值](../independent-antecedent-comparison/execution-public.json)、[公式](../independent-antecedent-comparison/formulas.md) | Q=NA、ΔD=+1/3、ΔR=−1/6及既有逐案守門；保持負結果 |
| [P3-08 公式](../independent-antecedent-policy/formulas.md)、[政策](../independent-antecedent-policy/policy.md) | 獨立前提政策的原定義與相容性邊界；不是本新政策改善的證據 |
| [FG 公式](../fresh-generation-check/formulas.md)、[rubric](../fresh-generation-check/review-rubric.md)、[引用](../fresh-generation-check/references.md) | 品質／問題深度、共同目標、候選及空交付的既有定義與外部文獻追溯 |
| [AC 公式](../action-contract/formulas.md) | 每案合法 action 與回傳證據的既有契約 |
| [P2](../observation-contract/report.md)、[P2b](../goal-completeness/report.md) | 專案中增加契約與自查沒有必然改善的負結果，支持以明確可辨識政策進行驗證 |
| [自主驗收與統計引用](../autonomous-iteration/acceptance.md)、[runbook](../autonomous-iteration/runbook.md) | 固定分母、門檻、錯誤控制、獨立真值、歷史不可改寫與有界自主預算 |
| [新政策模組](../../../benchmarks/fresh_generation_claim_evidence_policy.py)、[core](../../../benchmarks/fresh_generation_core.py)、[trial](../../../benchmarks/fresh_generation_trial.py) | 實際路由、提示全文、版本與封存，才是程式行為的依據 |

新政策不讀取 P3-10 私有 target 或 evidence ID。原始回答、來源、評審理由與匿名映射維持私有。外部文獻支持範圍沿用上述已記錄原始引用，不以工程測試替代其實證適用性。
