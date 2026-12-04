# Discovery Benchmark v1 — proposed separate development track

Purpose: open-ended hypothesis discovery, not classification of supplied claims. Keep historical evidence benchmarks and their acceptance unchanged. This is a new rubric, not a comparable historical Q scale.

## Frozen design before any model output
Select at most six new event families by input-only criteria, with point-in-time source receipts, goal, cutoff, horizon and identical evidence. Exclude previously exposed families. No supplied target hypotheses or answer list. Freeze dataset bytes, exposure list, prompts, model settings, output limits, scorer and blind mapping hashes. The first frozen cohort and results are in the pilot report.

Four arms: strong direct Astra, generic reflection, diverse sampling/ranking, structured Hypogen. All receive identical evidence, goal, maximum three hypotheses and one next question per case, equal token/tool budgets and requested model. Four batched generation workers and two blinded review workers are planned; any extra worker counts toward the eight-start cap. If internal revision cannot be matched within the budget, do not launch. Actual provider telemetry unknown until measured. No external paid calls or private transfer without authorization.

Each hypothesis states mechanism, independent antecedent, observable prediction, falsifier, and relevance. Next question specifies observation, feasible source/time, alternative readings and resulting update. No gold hypothesis list; reviewers assess plausibility, distinct mechanisms and non-obviousness relative to the supplied evidence, not global novelty. Independent source review is required for factual claims. Blind arm identities and randomize order independently in two reviews.

## Rubric
Q /12: novelty, mechanism, falsifiability, alignment, utility, grounding (0 absent/incorrect, 1 partial, 2 strong). D /8: focus, discrimination, feasibility, update (same anchors). Rate the delivered set as a whole; duplicate mechanisms do not earn novelty credit. Missing ratings fail completeness; unjustified empty delivery fails delivery. Major factual errors are hard failures. Each review must show paired mean Q and D gains >= 0.5 versus each control, with no mean regression in grounding, falsifiability, utility or alignment. These are proposed development gates only; no formal success, no replacement of original R@2 gate. Report individual axes, distinct mechanisms, and case-level failures. Do not infer information gain from uncalibrated confidence.

Later phase: time-separated evidence acquisition and update, with actual receipts and independently adjudicated outcomes; preregister before execution. Formal confirmation needs independent fresh data, intervals, sample size and resource telemetry; preserve original alpha ledger. No promotion based on this scorer.

## Status
First six-case run completed: four generation sessions, two blind reviews and one source/rubric review. The pilot gate failed. See [comparison report](v1-pilot-report.md) and [machine-readable results](v1-pilot-results.json). Existing historical acceptance remains in force.
