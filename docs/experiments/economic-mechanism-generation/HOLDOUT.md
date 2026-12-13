# Holdout confirmation of the research-lead instruction: preregistration (amendment 1 to PROTOCOL v1)

Status: **written 2026-12-08, before the holdout cohort was drawn and before any holdout call.** `research/economic_eval_holdout.py` seals this file's SHA-256 in `confirm-seal.json` and refuses to run if it changes. PROTOCOL.md is left untouched because the dev72 run seals it. This file amends it for the holdout.

## Why amend the protocol

PROTOCOL v1 named A1 vs A0 as the primary endpoint. The dev72 tuning runs ([EVALUATION.md](EVALUATION.md)) changed what is worth confirming:

- **The Hypogen arms lose:** A0–A3 lose to the native answer N on all seven backbones, and A1–A3 move the score by at most 0.08 against A0.
- **Choosing or repairing cards does not help:** S1 (complete card first) and S2 (format repair) leave the Hypogen card far below parity.
- **A1x beats N on dev72:** A1x adds one call that writes the top card from the validated shortlist, under a "research lead" instruction, with a mean score of 0.60 against N.
- **The instruction carries the gain:** Nx, a single native call with the same instruction and no candidates, does as well as A1x or better (A1x scores 0.38 against it). It also carries as few unsupported numbers.

The product change that dev72 points to is the instruction: write the top card with it. The shortlist could then serve as a checker. Dev72 cannot confirm this, for two reasons:

- The instruction was written after reading why dev72 cards lost.
- **Nx vs N was never judged on dev72.** The holdout is its first test, not a replication.

## What changes

| | PROTOCOL v1 | This amendment |
|---|---|---|
| Primary endpoint | A1 vs A0, plus A1 vs N parity | **Nx vs N** |
| Arms on the holdout | A0–A3, N | **N, A1 → A1sr → A1x, Nx** |
| Not run | — | A0, A2, A3: dev72 showed no separation among them, and the budget is fixed |

The original primary endpoint (A1 vs A0) is therefore **not tested on the holdout**, and any report must say so.

Every arm runs byte-identical to dev72:
- **Code:** the arm modules' hashes are sealed, and stage 2 re-checks stage 1's seal against today's code.
- **Prompts:** N uses #72's native prompt, A1x the S3 instruction and Nx the S3 instruction minus candidates. Their SHA-256 hashes are in the seal.
- **Repair and fallback:** A1sr applies S1 and S2 to the recorded A1 outputs, with no extra calls. A1x falls back to the A1sr card after two failed attempts.

## Sample

- **Holdout:** the 48 holdout events of the sealed cohort (`research/economic_eval_cohort.py`, rules unchanged since #78). That means 8-Ks filed 2026-10-01 to 2026-12-04, one per issuer, every earlier issuer excluded, and at most 12 per disclosure group.
- **Backbones:** all seven (Astra, Terra, Luna, Sol, Opus 5.5, Sonnet 5.5, Haiku 5.5).
- **Smoke test:** the full pipeline first runs on development event DEV01, with one `sol` judging pass on Nx vs N. Its only purpose is to show that the pipeline runs on the new cohort format. Its result is reported but is not evidence, and nothing is changed because of it. If it shows a bug, the fix is disclosed and the holdout starts from new output folders.
- **Privacy:** the cohort seal stores the EDGAR User-Agent, which holds a contact email, and the repository is public. Before any run, the `redact` phase replaces it with its SHA-256. Every run seal records the redacted file's hash.

## Comparisons and judges

| Comparison | Role | Judges |
|---|---|---|
| Nx vs N | primary | `sol` on all seven backbones; Opus on the four GPT backbones |
| A1x vs Nx | secondary | the same |
| A1x vs N | exploratory | `sol` only, and only if the budget allows (below) |

Ballots follow #72:
- The judge prompt and card projection are unchanged.
- Each pair gets two ballots with the positions swapped, in a new sealed random order (`econgen-order-<study>-confirm`).
- The scoring rules are those in EVALUATION.md: a disagreement counts as a tie, and the only delivered card wins.

**Cross-family judge:** each backbone's cards are scored by the other family's judge, Opus for GPT backbones and `sol` for Claude backbones. For Claude backbones this is the same ballot as the `sol` setting.

## Statistics

- **Per backbone:** paired score (win 1, tie 0.5, loss 0), bootstrap CI, exact sign test, and Holm across the seven backbones within each comparison and judge setting.
- **Pooled, the decision statistic:** for each event, average the decided backbone scores; then average over events. The 95% CI comes from a bootstrap over events. Events are one per issuer, so this is the issuer cluster bootstrap that PROTOCOL step 8 asks for. A sign test compares events above 0.5 with events below it.
- **Verdict per judge setting:** *above* when the pooled CI lies above 0.5, *below* when it lies below, otherwise *inconclusive*.

## Decision rules

### Primary: Nx vs N

| Outcome | Condition |
|---|---|
| **Confirmed** | *above* under both the `sol` and the cross-family judge, and no faithfulness degradation |
| Confirmed but less faithful | *above* under both judges, but Nx has more unsupported numbers than N |
| Supported by one judge | *above* under one judge and *inconclusive* under the other: not enough to change production |
| Judges disagree | *above* under one judge and *below* under the other |
| Not confirmed | *inconclusive* under both |
| Nx loses | *below* under at least one judge and *above* under neither |

- **Faithfulness degradation:** the number audit (dev72 rule 2, code unchanged) finds more class 5 numbers on Nx than on N in the pooled sign test at p < 0.05.
- **Per backbone:** "wins on backbone *b*" requires a score above 0.5 and a Holm-adjusted p < 0.05 under `sol`. "Wins on every backbone" requires this on all seven. It is reported, not required.
- **What "confirmed" allows:** the research-lead single call can be proposed as the top-card writer, with #61's shortlist kept as a checker. It does not by itself switch production (PROTOCOL acceptance gate). The human spot-check and per-criterion scoring are still missing.

### Secondary: A1x vs Nx

| Outcome | Condition |
|---|---|
| The shortlist adds | *above* under both judges |
| The shortlist costs | *below* under both judges |
| No detectable difference | otherwise |

- **Faithfulness gain** follows the dev72 rule: A1x has fewer class 5 numbers than Nx with pooled p < 0.05, in the same direction on at least five of seven backbones.

### Exploratory: A1x vs N

Pooled and per-backbone scores under `sol` are reported, with no decision.

## Pending ballots

- **Pending pairs:** a judge refusal leaves the pair pending. One retry pass is allowed.
- **After the retry:** pairs still pending are left out of the scores and reported with their count. A comparison with more than 10% of its pairs pending is marked incomplete.

## Budget and stopping rule

The user approved US$200 on 2026-12-08. Ballots by `sol` are priced at #72's mean cost per ballot. Every other call is priced from its receipt. Estimates come from dev72 receipts (`plan` phase):

| Step | Estimate (US$) | Cumulative |
|---|---:|---:|
| Smoke test on DEV01 (all arms, Nx vs N under `sol`) | 2 | 2 |
| Stage 1: N and A1 | 48 | 50 |
| Stage 2: A1x and Nx | 30 | 80 |
| Nx vs N: `sol` / Opus | 20 / 20 | 119 |
| A1x vs Nx: `sol` / Opus | 20 / 20 | 158 |
| A1x vs N: `sol` | 20 | 178 |

- **Order:** steps run in this order.
- **Stopping rule:** before each step of the module, its estimate is added to what has been spent. If the sum would pass US$200, the step does not start (`guard`), and every later comparison stays unrun.
- **What is reported:** cost and latency for each arm. Nx makes one call, as N does. A1x makes A1's calls plus one, which PROTOCOL gate (iii) needs.

## Non-claims and known threats

- **No returns:** the outcome is blind judge preference, not investment returns.
- **The instruction matches the judge:** the research-lead instruction asks for what the judge rewards (materiality, a rival explanation, a check that separates the two). A win can come from matching the rubric rather than from better research. The holdout does not remove this. The number audit checks faithfulness, and a human spot-check is still to do.
- **Unequal compute:** A1x makes one call more than Nx and than N.
- **Pretraining:** the backbones may know the issuers. The filings date from October to December 2026, likely after their training data, and outcomes are not scored, so knowledge of later events cannot help.
- **Scope:** 48 events, all from one quarter of 8-Ks. A general claim needs a larger replication (PROTOCOL step 2).

## Outputs

- `output/economic-generation-eval/holdout/`: stage 1, the unchanged harness, with `run-seal.json`.
- `output/economic-generation-eval/holdout-confirm/`: stage 2, with `confirm-seal.json`, `report/sol`, `report/cross` and `decision.json`.
- `output/economic-generation-eval/holdout-audit/`: the number audit.
- The smoke test uses the same names with `dev` in place of `holdout`.
