# P3-08 凍結政策文字

這段文字只附加於選用 `independent_antecedents_v1` 的 Hypogen stage 0 既有 instruction 末尾；既有內容順序保留。完整 suffix 是兩個換行字元加上下列段落，沒有另加標題；程式常數見 [fresh_generation_policy.py](../../../benchmarks/fresh_generation_policy.py)。本頁屬 opt-in 方法封存，production 與 `original` 預設都不套用。

> For a predictive claim, state an operational antecedent that can be checked independently of the outcome in `conditions`, and explain its link to the outcome in `mechanism`. A condition must not assert the same future change as `prediction`, or merely restate an accounting identity that entails it. Use the existing public observation fields to distinguish the antecedent observation from the outcome observation and the relevant period. Keep facts, unverified necessary conditions, and predicted outcomes distinct. If the available material supports only a boundary, prerequisite, or accounting decomposition, describe that scope explicitly in the existing text and retain the missing predictive link as a gap; do not present it as an independently supported outcome forecast. Preserve the original research goal and do not invent an antecedent, source, numeric threshold, date, or an extra candidate to fill a quota.

這是生成指引，沒有新增結構欄位、自評分數、模型回合或自動語義刪除器。以後若文字需要改變，須使用新的政策版本與新試驗；不能修改既有封存後再聲稱使用同一政策。相關邊界與公式見 [formulas.md](formulas.md)。
