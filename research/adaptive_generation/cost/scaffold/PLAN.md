# Where does evidence-cost comparison fail?

This follow-up uses the 18 airline measures and frozen Qwen/Llama weights from the evidence-cost experiment. The earlier two-option prompts produced a constant A response under mirrored prices. Here the formulas, fee table, order and response interface stay fixed. Change only the additional arithmetic shown immediately before the question.

| Condition | Extra information |
| --- | --- |
| Formula | None. Re-run the original recognition prompt in the same executable. |
| Addends | Print each choice's sum of fees as unevaluated integers. |
| Totals | Print each choice's correctly computed integer total. |
| Swapped totals | Print the two totals under reversed labels. The fee table stays correct. This intentionally inconsistent input is a diagnostic. |

Cross each condition with the two price assignments and two A/B permutations. The candidate pair stays algebraically equivalent. Compute the gold label directly from the fee table and the distinct variables in each expression. Use padded prompts of 192 model-native token positions and compare the same two final-token logits for A and B, assigning ties to A. No sampled tokens or additional model calls for judging. The run contains 288 prompts per model. Keep all results and verify prompt identity on replay.

The principal descriptive quantity is the number of 18 measures whose cheaper choice is predicted under **both prices and both orderings**. Also report accuracy, the count of correct switches within an order, A preference, and order-symmetrized logit decisions. The symmetrized analysis averages the compact-minus-expanded logit margin across the two label orders before deciding. A gold cost minimizer over the given pair serves as the exact baseline. For intentionally swapped totals, score against the real fee table and report the fraction following the incorrect displayed totals. Report the two models separately.

Interpret the Addends and Totals interventions as external computation. They progressively disclose the relevant quantities, change prompt text, and cannot isolate a model's latent arithmetic or rule-following ability. The data reuse the same 18 financial expressions drawn from three accounting substitutions, so the counts do not estimate performance on new tasks. Use this as a diagnostic extension, with no confirmatory significance claims.
