# Blind comparison of numerical parsing repairs

30 hand-authored synthetic cases, grouped evenly among numeric thresholds, percentage ranges, signed quotations, economic indicator routing and duration ambiguity. This is a targeted repair verification set, not a random sample of live questions or a test of hypothesis quality. It intentionally includes reproductions of reported defects and 10 unchanged controls. The cases were created after the fix and before model judging. Expected outcomes were authored by the experimenter. No preregistration or independent holdout. In particular, 1e3 notation is intentionally outside the fixed-point input grammar and should be rejected rather than treated as a partial numeric literal.

Baseline commit `83b0d2e7a35107fd2512584dc761c0c5659cdbfb` (#230). Fixed commit `243586e0388470ba2a06bbe16fd6b5d3139b5c00` (#231). Both outputs are from actual module calls in local worktrees. Input, truth, observed results and exact evaluator reasons are archived. Source hashes of the five relevant files were verified against each commit. Both methods used the same input and deterministic CPU only; no model generation cost. Not a measurement of whole-system latency.

Two blinded repetitions used six independent `codex exec` gpt-6.2-astra sessions, low effort, no tools or web search, three batches of ten per repetition. Left/right randomized per case per repetition with seed 74260. Judges saw task, input and anonymous outputs, never the version labels, original order, or truth key. Output format was one JSON array with A/B/tie and a short reason. Replies and prompts are archived. A single model family generated both repetitions, so votes are not independent human or cross-model reviews. If the two judgments disagree, the paired case is reported separately rather than chosen by either vote. All six replies parsed and thread hashes differed.

| Category | Cases | Baseline correct | Fixed correct | Blind preference fixed / baseline / tie / disagreement |
| --- | ---: | ---: | ---: | --- |
| Grouped thresholds | 6 | 1 | 6 | 5 / 0 / 1 / 0 |
| Percentage ranges | 6 | 2 | 6 | 4 / 0 / 2 / 0 |
| Signed amounts | 6 | 1 | 6 | 5 / 0 / 1 / 0 |
| Indicator routing | 6 | 3 | 6 | 3 / 0 / 3 / 0 |
| Durations | 6 | 3 | 6 | 3 / 0 / 3 / 0 |
| **Total** | **30** | **10** | **30** | **20 / 0 / 10 / 0** |

These are intentionally targeted examples. The 20 preferences all correspond to changed outputs, and the 10 ties to identical outputs. They are not an estimate of the population error rate or evidence that generation quality, actual forecasts, or financial returns improved. Same-data evaluation cannot rule out remaining parser regressions. The limited Core-only algebraic duplicate guard introduced by #231 is not included in this 30-case model-judge comparison.

Judge usage 83,664 input tokens, of which 47,616 were cached, and 1,864 output tokens. Using then-published standard API prices for gpt-6.2-astra ($8 per million uncached input, $0.40 cached input, $40 output), the estimate is $0.3819904, excluding the initial probe and any unsuccessful transport attempts. This is not subscription billing. Each version's deterministic inference consumes no model tokens.

## Files

- `cases.json` has synthetic inputs and experimenter-defined expected outputs.
- `old.json` and `new.json` are actual deterministic outputs in matching case order.
- `prompt_*.txt` contains the exact anonymized judge prompts, `reply_*.json` contains their verbatim replies and usage. `mapping.json` records the randomized version positions.
- `results.json` records per-case correctness, independent votes, and separate disagreement status.
- Run `python research/hypogen2/numeric_repair_blind/replay.py` from the repo root to verify totals and judge replies without new model calls.

## Historical candidate replay

A secondary audit reused the eight archived V18 Astra-generated candidate cards from four earlier cases, D04, D06, D10 and D12. Both code versions received the same reconstructed visible context and same frozen candidate content. `auto_questions.rejection` returned no numerical-evidence rejection for all eight cards in both versions. No language-model calls or selection reruns were made in this secondary audit. These are previously used cases, not fresh or independently representative samples. There was no observed impact on acceptance, and this cannot determine whether the generator, selector or delivered hypotheses improved. Inputs and outputs are preserved in `archived_candidates.json`, `cand_old.json` and `cand_new.json`.
