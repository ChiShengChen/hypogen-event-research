# Evidence costs and faithful economic checks

Locked on 2026-12-15 (Taipei), after inspecting the data schema, closure of all 16 source rows and prompt sizes, before generating answers. A development experiment on merged Hypogen f97e2d7. It does not modify either production profile. It tests the verification step of a hypothesis, conditional on a specified metric. It cannot identify improvements in proposing economic mechanisms or in forecasting.

## Design

Start with 18 financial or unit-economic measures. For each, give either the compact draft or its accounting expansion. The drafts use exactly one of r,c,o or its two complementary fields under r=c+o. All other fields are algebraically independent for this experiment. The model writes an expression, with no list of candidates, no issuer names, financial values or outcome access. This is a constrained rewrite using a given identity. It is not discovery of the identity.

In regime 0 one of the two complementary fields costs 3 and all others cost 1. In regime 1 the compact field costs 3 and the others cost 1. These are hypothetical retrieval fees. The budget is two plus the number of distinct non-triangle inputs in the target. Therefore only the compact route fits in 0 and only the expansion fits in 1 among those two routes. The draft and all final metrics are the same across regimes. Exact monetary or time costs are unknown. Also report equal-price distinct fields separately. Do not call them minutes.

## Frozen conditions

Use V4 frozen Qwen and Llama Q4_K_M CPU weights and its decoder with 192 input IDs after padding and exactly 24 generated tokens. Top 32, temperature 0.65, no rerolls. Only read the first line. Take the same model and draft seed across five calls. N receives unit prices throughout. G0 and G1 receive each true price vector. H0 and H1 receive that vector and an explicit instruction to avoid the high-priced variable. Each call is reused where applicable. Score G under true and swapped prices. The swapped comparison uses the matched other-regime answer, without another model call. Score N in both regimes. Equal token allocations do not ensure equal effective output lengths or wall time.

Primary success requires a legal arithmetic expression equivalent to the initial measurement and within the true budget. Restrict syntax to r,c,o,p,f,m,s, binary + - * /, unary signs and parentheses. Cap at 48 AST nodes. Reject calls, constants and unrecognized syntax. Require exact algebra after substituting o=r-c, a defined expression and exact equality on all 16 archived rows. Charge all syntactically read fields once, including canceled terms. Failures count as zero. Report domain caveats for rational identities. The archive is reused as a numerical check, never as 16 independent generations per expression.

Primary comparison is true G minus swapped G. Also require true G to exceed N. Average over both regimes, both drafts and both models per metric before comparing, with descriptive paired 97.5% percentile intervals resampling the 18 metrics 50,000 times (NumPy seed 161215). Both lower bounds must exceed zero to declare a positive development signal. Metrics share three identities. Report results separately by these three groups and avoid population or deployment claims. A directional response requires success in both regimes of a single model and draft. Report strict paired switch rates and each family's full denominator. H, draft reuse, cheapest certified rewrite and an oracle choosing from both generated answers are diagnostics. Report raw equivalence, branch-specific results, and invalid generations.

## Real disclosure control

Use all 16 Q2 rows in benchmarks/airline_outcomes_2024.json and airline_outcomes_2025.json, with source links and prior forecasts from the price-volume-profit archive. For each metric computable in the archived economic first and rival implied records, compare absolute distance to the realized metric using both routes. Skip fuel-dependent metrics in this specific comparison because the predictions contain no fuel. Confirm identical verdicts after converting underlying numeric fields to exact decimal fractions and deriving operating profit as revenue minus cost. This validates preservation of a decision. It is not a new accuracy trial. Report the number of direct field reads and the number saved by sharing already retrieved fields across checks.

All models, prompts, decoding settings, data sources, pricing regimes, and endpoints above are fixed for this run. No user content or model weights belong in the response archive.
