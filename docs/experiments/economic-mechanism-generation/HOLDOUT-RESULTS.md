# Holdout results: the research-lead instruction

Status: **run finished 2026-12-11.** The plan is [HOLDOUT.md](HOLDOUT.md), written before the cohort was drawn. Its hash, the prompts' hashes and the code hashes are in the run's `confirm-seal.json`. No rule was changed after the run started.

## Result in brief

- **Primary, Nx vs N: confirmed.** A single native call under the research-lead instruction beats the plain native answer under both judge settings, and its numbers are better sourced.
- **Secondary, A1x vs Nx: the shortlist costs.** Adding Hypogen's validated shortlist to the same instruction scores below the single call under both judge settings. The number audit shows no faithfulness gain.
- **Exploratory, A1x vs N:** 0.55 under `sol`. The interval is just above 0.5 and the sign test is not significant.
- **Not tested:** PROTOCOL v1's original primary endpoint, A1 vs A0, was not run on the holdout.

The outcome is blind judge preference. It says nothing about returns, and the instruction asks for what the judge rewards.

## Sample and completeness

- 48 holdout events, one per issuer, from 8-Ks filed 2026-10-01 to 2026-12-04. The sealed cohort is in [cohort/](cohort/).
- Seven backbones, so 336 pairs per comparison. No ballot is pending in the three planned comparisons.
- The Claude backbones ran on 2026-12-08 and the GPT backbones on 2026-12-11, after the Codex quota reset. The code and prompts are the sealed ones on both days.
- Cards missing or replaced:

  | Arm | Cards delivered | Notes |
  |---|---:|---|
  | N | 336 | |
  | A1 | 306 | 30 cells with no valid card: Luna 13, Haiku 11, Sonnet 4, Terra 2 |
  | A1sr | 333 | |
  | A1x | 333 | 4 of them fall back to the A1sr card |
  | Nx | 333 | |

  A pair with only one delivered card goes to that card, as the plan says.

## Pooled scores

A score above 0.5 means the first arm is preferred. The interval is a 95% bootstrap over events. "Events" counts events above and below 0.5.

| Comparison | Judge setting | Score | 95% CI | Events above / below | Sign test p | Verdict |
|---|---|---:|---|---:|---:|---|
| Nx vs N | `sol` | 0.683 | 0.625–0.740 | 38 / 8 | < 0.001 | above |
| Nx vs N | cross-family | 0.751 | 0.695–0.805 | 41 / 5 | < 0.001 | above |
| A1x vs Nx | `sol` | 0.432 | 0.384–0.482 | 12 / 30 | 0.008 | below |
| A1x vs Nx | cross-family | 0.357 | 0.310–0.406 | 6 / 36 | < 0.001 | below |
| A1x vs N | `sol` | 0.554 | 0.503–0.606 | 25 / 14 | 0.108 | above |

The exploratory comparison was judged by `sol` only, as planned. The `cross` report lists it as incomplete for that reason.

## Per backbone

Scores, with the Holm-adjusted sign test p in brackets. Claude backbones have one judge setting, because their cross-family judge is `sol`.

| Backbone | Nx vs N, `sol` | Nx vs N, Opus | A1x vs Nx, `sol` | A1x vs Nx, Opus | A1x vs N, `sol` |
|---|---:|---:|---:|---:|---:|
| Astra | 0.64 (0.16) | 0.78 (< 0.001) | 0.31 (0.02) | 0.18 (< 0.001) | 0.44 (1.0) |
| Terra | 0.56 (0.88) | 0.64 (0.14) | 0.35 (0.10) | 0.24 (< 0.001) | 0.35 (0.14) |
| Luna | 0.54 (0.88) | 0.61 (0.14) | 0.52 (1.0) | 0.42 (0.91) | 0.53 (1.0) |
| Sol | 0.63 (0.20) | 0.81 (< 0.001) | 0.41 (0.65) | 0.24 (< 0.001) | 0.44 (1.0) |
| Opus | 0.84 (< 0.001) | — | 0.55 (1.0) | — | 0.80 (< 0.001) |
| Sonnet | 0.78 (< 0.001) | — | 0.55 (1.0) | — | 0.75 (0.001) |
| Haiku | 0.79 (< 0.001) | — | 0.32 (0.05) | — | 0.56 (1.0) |

- **Nx vs N.** Every backbone scores above 0.5. Under `sol`, only the three Claude backbones pass the per-backbone test. "Wins on every backbone" is therefore not met. The plan reports it and does not require it.
- **A1x vs Nx.** The loss comes from the GPT backbones and Haiku. On Opus and Sonnet the two arms are not distinguishable.
- **A1x vs N.** The pooled 0.55 hides a split: A1x wins clearly on Opus and Sonnet, and scores below 0.5 on Astra, Terra and Sol.

## Number audit

Rule 2 of the dev72 audit, code unchanged. "No source" counts numbers that match nothing in the evidence.

| Arm | Cards | Numbers per card | No-source numbers per card | Cards with a no-source number |
|---|---:|---:|---:|---:|
| N | 336 | 1.75 | 0.283 | 17.6% |
| Nx | 333 | 2.14 | 0.090 | 7.2% |
| A1x | 333 | 1.72 | 0.075 | 5.7% |
| A1sr | 333 | 0.46 | 0.021 | 1.8% |

| Comparison | Fewer / same / more | Mean difference | Sign test p |
|---|---:|---:|---:|
| Nx vs N | 51 / 271 / 11 | −0.195 | < 0.001 |
| A1x vs Nx | 16 / 303 / 11 | −0.015 | 0.44 |
| A1x vs N | 53 / 268 / 12 | −0.210 | < 0.001 |

- **No faithfulness degradation.** Nx carries fewer no-source numbers than N.
- **No faithfulness gain from the shortlist.** A1x against Nx has p = 0.44, with three of seven backbones in the direction of fewer.

## Decisions under the preregistered rules

| Endpoint | Outcome | Why |
|---|---|---|
| Primary: Nx vs N | **Confirmed** | *above* under both judge settings, no faithfulness degradation |
| Secondary: A1x vs Nx | **The shortlist costs** | *below* under both judge settings; no faithfulness gain |
| Exploratory: A1x vs N | reported, no decision | |

**What "confirmed" allows.** The research-lead single call can be proposed as the top-card writer. This result does not switch production. The human spot-check and per-criterion scoring in PROTOCOL's acceptance gate are still missing.

**What it does not support.** The holdout gives no evidence that Hypogen's shortlist improves the top card. Using the shortlist as a checker, as HOLDOUT.md suggests, is untested here.

## Cost and latency

| Arm | Calls | Generation cost (US$) | Median seconds per call |
|---|---:|---:|---:|
| N | 336 | 11.56 | 17 |
| Nx | 342 | 10.11 | 19 |
| A1 | 395 | 34.37 | 63 |
| A1x, on top of A1 | 348 | 15.48 | 19 |

- A1x needs A1's calls plus one, so its card costs about US$0.15 per event and backbone, against about US$0.03 for Nx or N.
- Total: US$161.75 of the US$200 budget, including the smoke test (US$2.45) and ballots priced as the plan states. The stopping rule never triggered.

## Limits

- **The instruction matches the judge.** It asks for materiality, a rival explanation and a discriminating check, which the judge rewards. A win can come from matching the rubric.
- **Judge families disagree on size.** Opus as judge prefers Nx more strongly than `sol` does on the GPT backbones (0.61–0.81 against 0.54–0.64), and penalises A1x more.
- **Unequal compute.** A1x makes one call more than Nx.
- **Scope.** 48 events from one quarter of 8-Ks.
- **No outcome data.** Two outcome measures are still open: the paper-trading backtest, which reports in January 2027, and settlement of the cards' financial-statement claims against XBRL, which starts when the 2026 annual reports are filed.

## Files

- [cohort/](cohort/): the sealed cohort, with the EDGAR contact replaced by its hash.
- [holdout-results/](holdout-results/): `decision.json`, pooled and per-backbone tables for both judge settings, and the audit tables.
- Cards, ballots and receipts stay in `output/economic-generation-eval/holdout*` and are not committed.
