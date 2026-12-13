# Confirmation of the review-and-patch arm (Nr4) on a fresh cohort: preregistration

Status: **written 2026-12-13, before the cohort was drawn and before any call.** `research/economic_eval_fresh.py` seals this file's SHA-256 in `fresh-seal.json` and refuses to run if it changes. Production stays at #61.

## Why

[REVISE.md](REVISE.md) reports that Nr4 beats the native Terra card on 36 events (0.96 under `sol`). That is a development result:

- The arm was tuned on the holdout's Terra ballots, and its two later changes were written from dev72 and the development events.
- dev72's events are from 2024, inside the backbones' training data.
- Nr4 was never judged against the generic second pass (Ng), and never by the Opus judge.

This plan tests the frozen arm once, on events no version of it has seen.

## What is tested

Every arm runs as recorded. No arm code or prompt is edited; the prompts' SHA-256 hashes are in the seal.

| Arm | Calls | Source |
|---|---:|---|
| N | 1 | #72's native prompt (`economic_eval.py`) |
| Nr4 | 2 | N's card, then one review-and-patch call (`economic_eval_revise_v4.py`) |
| Ng | 2 | N's card, then one generic second pass (`economic_eval_revise_control.py`) |
| Nx | 1 | the research-lead instruction (`economic_eval_control.py`) |

Backbone: **Terra only** (`gpt-6.1-terra`), medium effort, no tools, up to 2 attempts per call, as before. The goal set on 2026-12-12 was to beat native Terra. Astra is not run: its review calls cost about 13 times Terra's and timed out often on 2026-12-13.

## Sample

- **Cohort:** 48 events, one per issuer, from 8-Ks filed **2026-12-05 to 2026-12-11**. The window opens the day after the holdout cohort's closes.
- **Rules:** the sealed builder (`economic_eval_cohort.py`), unchanged: #72's excerpt rule, the non-operating screen, at most 12 events per disclosure group, filings visited in salted SHA-256 order (salt `econgen-2026q4-fresh`).
- **Exclusions:** every issuer in any committed file or archive. That now includes the 60 issuers of the first cohort.
- **No development split.** Nothing may be tuned on this cohort, so none is drawn.
- **If the window is too small:** the builder stops with an error. The window is not widened; the shortfall is reported and the plan is amended in a new file before any call.
- **Privacy:** EDGAR needs a contact email in the User-Agent. The cohort step replaces it in the seal with its SHA-256 before any run hashes the seal.

The earlier nine-week window held 12,132 8-Ks and the builder examined 288 of them to fill 60 places, so one week should hold enough.

## Comparisons and judges

| Comparison | Role | Question |
|---|---|---|
| Nr4 vs N | primary | Does the patched card beat the native card it started from? |
| Nr4 vs Ng | secondary | Does the defect list add to a second pass with the same extra call? |
| Nr4 vs Nx | secondary | Does Nr4 beat the single research-lead call, which costs half as much? |

Each comparison is judged by `sol` and by Opus (cross-family for a GPT backbone). The judge prompt, the card projection and the scoring are #72's, unchanged: two ballots per pair with the positions swapped, in a sealed random order (`econgen-order-fresh-nr4`); the same arm on both ballots is a win, anything else a tie. A pair whose two cards are identical is a tie without ballots.

## Statistics

- **Score:** win 1, tie 0.5, loss 0, averaged over events. The 95% interval is a bootstrap over events; events are one per issuer.
- **Verdict per judge:** *above* when the interval lies above 0.5, *below* when it lies below, otherwise *inconclusive*.
- **Sign test:** exact, on decided events. For the two secondary comparisons the Holm-adjusted value is reported within each judge.
- **Number audit:** the rule from REVISE.md (`untraceable`) counts numbers on each card that it cannot trace to the evidence. Nr4 is *less faithful* if more events have more such numbers on Nr4 than on N, at p < 0.05 by sign test.

## Decision rules

### Primary: Nr4 vs N

| Outcome | Condition |
|---|---|
| **Confirmed** | *above* under both judges, and not less faithful |
| Confirmed but less faithful | *above* under both judges, and less faithful |
| Supported by one judge | *above* under one, *inconclusive* under the other |
| Judges disagree | *above* under one, *below* under the other |
| Not confirmed | *inconclusive* under both |
| Nr4 loses | *below* under at least one, *above* under neither |

"Confirmed" means Nr4 can be proposed as the top-card writer on Terra. It does not switch production: PROTOCOL's acceptance gate still asks for a human blind check.

### Secondary: Nr4 vs Ng, Nr4 vs Nx

*Nr4 ahead* when *above* under both judges, *Nr4 behind* when *below* under both, otherwise *no detectable difference*. On REVISE.md's figures (0.68 against Ng for version 2, 0.60 against Nx), 48 events on one backbone can settle the first and probably not the second. An inconclusive Nr4 vs Nx is a likely result and will be reported as that, not as a tie.

### Pending pairs

A judge refusal leaves a pair pending; one retry pass is allowed. A comparison with more than 10% of its delivered pairs still pending is marked incomplete. If N delivers no card for an event, Nr4 and Ng cannot be written; the event is left out of those comparisons and counted.

## Known fault, left in

Nr4's retry passes any failure reason to the model as a refusal, including a timeout. On Astra this probably inflated the score (REVISE.md). The arm is frozen, so the fault stays. The report gives the number of retried cards and the score on single-attempt cards beside the main score. On Terra, none of the 36 Nr4 cards written so far needed a retry.

## Budget and stopping rule

Priced from the receipts of earlier Terra runs (`plan` phase), with `sol` ballots at #72's mean cost:

| Step | Estimate (US$) | Cumulative |
|---|---:|---:|
| Generate N, Nr4, Ng, Nx | 1.6 | 1.6 |
| Nr4 vs N: `sol` / Opus | 2.5 / 3.2 | 7.2 |
| Nr4 vs Ng: `sol` / Opus | 2.5 / 3.2 | 12.9 |
| Nr4 vs Nx: `sol` / Opus | 2.5 / 3.2 | 18.5 |

- **Cap: US$25**, which includes everything already spent in the run folder.
- **Order:** the steps run in the order above.
- **Stopping rule:** before each step its estimate is added to the amount spent. If the sum would pass the cap, the step does not start and every later comparison stays unrun (`guard`).
- The Terra and `sol` calls run on the Codex subscription, so the figures are API-equivalent, as in the earlier studies.

## Non-claims and known threats

- **Judge preference only.** No outcome is scored. Nr4's defect list names what these judges reward, as the research-lead instruction did. A win shows the patched structure is preferred on unseen events, not that the research is better.
- **Both judges share one prompt.** A second judge family checks family bias, not a rubric the instruction was written against.
- **Unequal compute.** Nr4 makes two calls, N and Nx one. Ng controls for this.
- **One backbone, one week of filings.** The result is for Terra on 8-Ks of 5–11 December 2026.
- **Pretraining.** The filings postdate the backbones' training data, and outcomes are not scored.
- **Not tested here:** settlement against XBRL. On dev72 the fixed decomposer gave Nr4 a playbook for 14 of 48 cards and N for 11 of 48 ([stance-dossier](../stance-dossier/README.md)).

## Outputs

- `docs/experiments/economic-mechanism-generation/cohort-fresh/`: the sealed cohort.
- `output/economic-generation-eval/fresh-nr4/`: calls, cards, `fresh-seal.json`, `orders.json`, and `report/` with `pairs.csv`, `summary.json` and `decision.json`.

```bash
SEC_USER_AGENT="Name contact@example.com" python -m research.economic_eval_fresh cohort
python -m research.economic_eval_fresh plan
python -m research.economic_eval_fresh generate
python -m research.economic_eval_fresh judge --pair Nr4vN --judge sol     # then opus; then Nr4vNg, Nr4vNx
python -m research.economic_eval_fresh report
python -m pytest -q tests/test_economic_eval_fresh.py
```
