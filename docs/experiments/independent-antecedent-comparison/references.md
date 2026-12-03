# P3-10 方法引用與支持範圍

本輪不增加外部文獻效果主張。下列版本化專案來源提供實際方法與限制；P3-09 來源準備已合併為 `096aab93f836f752a91c00ef7dcf8244d563efb9`，完成態狀態及保存 hashes 見[來源續作報告](../independent-antecedent-source-preflight/continuation-report.md)。本輪公開方法 commit/tree 與全部依賴 byte hashes 在第一個實驗啟動前另存外部 execution seal，避免自指雜湊。沒有閱讀本輪新模型答案或評分來決定方法。

| 來源 | 本輪沿用的範圍 |
| --- | --- |
| [P3-09 source selection](../independent-antecedent-source-preflight/source-selection.md)、[opt-in validator](../../../benchmarks/fresh_generation_selection_next240.py) | 下一固定 240 筆來源框的資格、排序、暴露、去重與六案來源；最終 private inputs 才決定本輪 dataset hash，不在公開文件列案名或原文 |
| [P3-08 policy](../independent-antecedent-policy/policy.md)、[protocol](../independent-antecedent-policy/protocol.json)、[formulas](../independent-antecedent-policy/formulas.md)、[實作](../../../benchmarks/fresh_generation_policy.py) | 僅 Hypogen stage 0 的固定 independent-antecedent suffix、版本 opt-in、不改 schema/gates/rubric/budget；工程驗證不等於品質效果 |
| [P3-07 plan](../sealed-handoff-comparison/plan.md)、[protocol](../sealed-handoff-comparison/protocol.json)、[worker delivery](../sealed-handoff-comparison/worker-delivery.md) | 八 request 的共同交付、paired completion barrier、same-model fresh workers、原模板與啟動失敗記帳；不沿用其案例分母或本輪效果 |
| [P3-06 handoff](../sealed-worker-handoff/plan.md)、[formulas](../sealed-worker-handoff/formulas.md)、[helper](../../../benchmarks/fresh_generation_handoff.py) | dispatch-bound sealed packet、外部 expected seal、單一 response、range 限制及完整性不能證明隔離／全讀／真值 |
| [FG formulas](../fresh-generation-check/formulas.md)、[review rubric](../fresh-generation-check/review-rubric.md)、[references](../fresh-generation-check/references.md) | 初始全候選品質、第一問深度、共同目標、固定分母、所有逐案守門、兩輪要求及原始外部文獻 |
| [AC formulas](../action-contract/formulas.md)、[review rubric](../action-contract/review-rubric.md) | v2 legal menu、invalid-action receipt 與成本、first-action legality、全階段零違規及逐案不退步 |
| [native trial](../../../benchmarks/fresh_generation_trial.py)、[core](../../../benchmarks/fresh_generation_core.py)、[review](../../../benchmarks/fresh_generation_review.py) | 原生 source validation、request/response schema、固定 stage、anonymous projection、ingest/replay/report；本輪 controller 不代換它們 |
| [autonomous runbook](../autonomous-iteration/runbook.md)、[policy](../autonomous-iteration/policy.json)、[acceptance](../autonomous-iteration/acceptance.md) | 八實際啟動、零新增外部付費、六案／兩步、negative-result 保存、正式確認與實際遙測、持久封存及獨立合併審查 |

正式資料集的來源收據、selection/exposure 審查、確切時間、節錄位置、限制及引文留在私有封存。公開 hash 支持版本與 bytes 的識別，不替代語義來源審查。歷史試驗使用其原封存版本重播，本輪不修改或重算歷史試驗。
