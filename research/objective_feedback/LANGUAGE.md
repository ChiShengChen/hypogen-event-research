# Independent language-model protocol

**15 December 2026, Taipei.** Separate, small paired pilot following the numerical protocol. Lock before collecting any scored language-model output. Only synthetic evidence. No tuning or substitution of neural answers for missing LM calls.

### Hidden law and objective

12 independent packets × four unrelated tasks, using NumPy default_rng(71351). Within each task choose three distinct nonzero coefficients, each ±1, among 12. Draw 12 independent rows of 12 Rademacher predictors. The response is their signed sum plus independent integer noise (−1,0,+1) with probabilities (0.125,0.75,0.125). No rejection or test-label filtering. The verifier operates on the same 12 labeled rows seen by all models. The exact generating equation is hidden. Measure generalization analytically under independent Rademacher covariates, where the excess prediction MSE equals the squared coefficient error. The goal is to **generate a signed equation**, with no candidate list and no ground truth released in context.

### Budget and comparisons

One first draw per packet, five separate revisions sharing those exact four initial answers. Fresh tool-disabled, read-only ephemeral Codex sessions. Structured output only. Use gpt-6.1-terra with low effort. If setup fails, use medium, then gpt-6.2-astra low, then the CLI default. Keep the first working configuration fixed for the entire run. Maximum 80 invocations including setup, failed requests and retries. Retry only technical failures, at most one retry per scored call within that cap. Stop if initial packet lacks a syntactically valid equation for any row. For malformed revisions report raw validity and count as a miss, charge 12 excess squared error (the maximum), and keep the initial equation for selection. Save prompts, outputs, usage, timestamps and settings, never hidden reasoning, credentials or session IDs. Randomize revision order per packet, seed 71352.

| Key | Extra information available for revision |
|---|---|
| self | First equation only |
| score | Visible residual sum of squares (RSS) |
| gradient | RSS and Xᵀ(y−Xh₀), the negative half-gradient |
| permuted | RSS and the same gradient entries in randomly permuted feature order, treated as aligned |
| static | RSS and Xᵀy, the analogous statistic at zero |

Every arm sees the evidence and same task objective. The two valid vectors are deterministic given the original context and draft. Their difference can be computed analytically. The permuted vector is a corruption control. Never use it in a deployed system. No informative vector contains newly acquired observations. Same number of calls, different token counts. Distinct from the orthogonal representation experiment, these interventions add text.

### Estimand and failure rule

Primary LM contrast is raw exact recovery for gradient minus score in percentage points. Average within packet. Paired percentile interval with 10,000 packet draws (seed 71353) and two-sided exact sign-flip p over 4,096 packet swaps conditional on exchangeability. Support only if the interval is strictly above zero and p < 0.05. Incomplete packets preclude this claim. Secondary comparisons include self, static, permuted, original, earliest lowest-RSS selection, repairs, breaks, and conditional projected updates h₀ + Xᵀ(y−Xh₀)/12 projected to the grammar. Compare also marginal top-three correlation and exhaustive minimum RSS. Comparisons to deterministic solvers do not equate costs. No pooling with other studies, no inference about a different checkpoint or natural-language scientific utility. The interval is descriptive for 12 batches. Report failures, even if the pilot is inconclusive.
