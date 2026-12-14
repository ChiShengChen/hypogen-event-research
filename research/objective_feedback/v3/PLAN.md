# Operator discovery at a fixed token budget

Decision record • 15 December 2026, Taipei. Follow-up to the three-call comparison in PR #106. This is a new study. An unrelated format and speed check used two raw models on the simple function x+9. No study output has been generated at protocol lock. This time-ordered repository record has no independent registration.

## Question

Does giving an aligned error vector improve discovery of executable rules when neither the operators nor their number are stated? Can spending half the revision budget on a static view beat both repeats? Use two genuinely distinct frozen pretrained families, Qwen2.5-Coder-0.5B-Instruct and SmolLM2-360M-Instruct, in CPU Q4_K_M precision. They share the task and decoding policy. No model calls to a hosted service, optimizer steps, activation steering, access to tools or fine-tuning. Model size, pretraining, quantization error and FLOPs are not matched. There is no population of models over which to infer.

## Design

Use 36 fixed distinct integer-valued rules across six strata, two independently drawn support panels per rule and the same panels for both models. Use NumPy seed 26121581. Randomly draw eight distinct input pairs per panel from the integer square [-4,4]^2. Reject a panel if any other target in the 36-rule study agrees on all eight points, or if all targets on the panel are constant for the current rule. Keep all other panels. No filter based on model behavior. Use the complement inside the square for interpolation and all pairs in [-8,8]^2 outside the smaller square for extrapolation. Each episode therefore has 73+208=281 withheld evaluations. No test feedback to the generator or selector. The model receives no operator menu, dictionary, examples of code solutions or target family. It completes the body of a two-variable Python function. This is open expression generation with a bounded numeric evaluator, not unlimited program synthesis. Equivalent expressions count as matches by behavior. Invalid outputs count as misses.

A common draft D is followed by two independent draws for each kind of prompt.

* F uses the original input as a fresh restart.
* C shows the draft and sum of squared errors on the visible examples.
* G adds the ordered target-minus-prediction vector, the negative gradient with respect to predicted values for half squared error.
* P gives the same field with a random nonzero cyclic shift as a deliberately misaligned control, seed 26121582. Constant vectors may remain unchanged. Never exclude these cases.
* T shows the ordered targets as a fixed vector beside draft and score. This is the negative gradient at a zero prediction. All drafts and revisions already see the raw examples.

For the vector, round to the nearest integer and clip to [-99,99]. The score uses unrounded predictions. A failed draft is displayed as invalid and replaced by zero for feedback computation only. Only the original draft is eligible as draft. Never retry a wrong or malformed answer. No model conditions on a sibling revision. All feedback is deterministic given the original context, draft and shift.

## Resource constraint

Allow exactly 208 native input token positions including chat formatting and completion prefix, plus 24 autoregressive draws per call. Right-pad the user text field with native whitespace tokens before the end marker. Sample every position, even after a terminator. Score only the first expression before newline or end of turn. No recycling or candidate extraction from the tail. Log every token, effective unpadded length, first-line length, prompt, raw text and sampling seed. Report the effective lengths as a check on what equality means. Identical prefixes may reuse a KV cache. Per evaluated policy use exactly 3 calls, 624 input positions and 72 sampled tokens. This equalizes allocated native tokens, not characters, effective pre-termination tokens or wall time. Use top-32, temperature 0.65, a fixed per-slot random stream and no grammar assistance. No selection over multiple completions embedded in one call.

## Estimands and decisions

The primary outcome is exact behavioral recovery on all 281 withheld points after selecting the lowest support SSE, draft first on ties. A partial or invalid expression on the support is ineligible. If every candidate fails, the episode scores zero. Average the two revision orders. For GT average across both orders of each G_i,T_j pairing, always select from exactly three candidates. No best-of-four pooling. Compare FF, CC, GG, PP, TT, GT with the same budget. Include raw proposals, distinct behavior, support fit, oracle coverage and selection regret. The second outcome is fraction of withheld points answered correctly. Report interpolation and extrapolation separately. The statistical unit is the rule. Average panels and the two named models within rule. Use 20,000 paired percentile resamples, resampling six rules with replacement within each stratum, seed 26121583. The benchmark is curated. These intervals describe sensitivity to task composition.

Four prespecified contrasts are GG minus PP, GG minus CC, GT minus GG and GT minus TT. Use two-sided 98.75% intervals (Bonferroni family of four). Call aligned feedback beneficial only if both its lower bounds exceed zero. Apply the same test for mixing versus both repeats. Show each model separately and do not interpret a positive pooled result as replication across families without positive point estimates in both. A stratified comparison by operator group and any symbolic or further diagnostic controls are descriptive. Do not change decoding after seeing study results. Log any technical corrections and preserve the original protocol.
