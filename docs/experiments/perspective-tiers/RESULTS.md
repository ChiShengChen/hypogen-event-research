# Does structured perspective questioning improve on direct prompting?

We generated three sets of questions for each of 12 previously studied issuer disclosures using GPT-6-Luna, GPT-6.1-Terra and GPT-6.2-Astra. Within each backbone, Hypogen and direct prompting received the same cutoff, evidence, output schema and medium reasoning effort. Hypogen used the production perspective prompt and validation loop at commit 2668749. Each completed pair was judged by GPT-6.2-Sol in two fresh sessions with reversed display order. Both arms used the same required fields for a premise, main question, counter-question, public check, alternative observations and evidence references. No retrieval tools were enabled.

## Table 1. Within-backbone blinded preference for Hypogen

| Model | Issuers | Score | 95% CI | W | T | L | Order split | Holm p |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Luna | 12 | 1.000 | 1.000–1.000 | 12 | 0 | 0 | 0 | 0.0015 |
| Terra | 12 | 1.000 | 1.000–1.000 | 12 | 0 | 0 | 0 | 0.0015 |
| Astra | 12 | 0.792 | 0.542–1.000 | 9 | 0 | 2 | 1 | 0.0654 |

Score is the mean of both presentation orders within issuer (1 = Hypogen, 0.5 = tie, 0 = direct). W, T and L require agreement across orders. Order split counts all other cases and can reflect either order effects or judge sampling variability. Score intervals use 20,000 issuer bootstrap draws and collapse at the ceiling when every score is 1. As a sensitivity check, exact 95% binomial intervals for a win in both orders are 73.5–100% for 12/12 and 42.8–94.5% for 9/12. P values use two-sided exact paired sign flips with Holm adjustment for three backbone comparisons.

## Table 2. Generation resources per event and structural compliance

| Model | Arm | Valid | Calls | Input | Cached | Output | Seconds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Luna | direct | 12/12 | 12 | 11576 | 4181 | 1333 | 29.4 |
| Luna | hypogen | 12/12 | 12 | 11706 | 4373 | 1514 | 33.9 |
| Terra | direct | 12/12 | 12 | 12203 | 6293 | 1237 | 29.1 |
| Terra | hypogen | 12/12 | 12 | 12332 | 9280 | 1284 | 30.1 |
| Astra | direct | 12/12 | 12 | 13710 | 4267 | 1656 | 44.3 |
| Astra | hypogen | 12/12 | 12 | 14334 | 4949 | 1660 | 48.9 |

Valid is the number of bundles satisfying the production validator. Calls is the total for the arm. Token columns are mean CLI-reported counts per issuer, including retries. Cached input is a subset of input. Seconds is median elapsed generation time under concurrent dispatch. Judging costs are excluded. Dollar costs were not measured.

## Interpretation

Observed Hypogen preference scores were Luna 1.000 (adjusted p = 0.0015); Terra 1.000 (adjusted p = 0.0015); Astra 0.792 (adjusted p = 0.0654). Hypogen was preferred to direct prompting for Luna and Terra after multiplicity adjustment. Astra favored Hypogen descriptively but did not meet the 0.05 threshold.

This is a development-set comparison of question bundles. One draw per event and arm cannot estimate generation stability. A single related-family judge evaluates perceived research utility. The judge rubric rewards the same properties targeted by the Hypogen prompt. No human ratings, subsequent outcomes, one-hour evidence searches or unseen issuers were measured. Cross-backbone absolute quality was not rated.
