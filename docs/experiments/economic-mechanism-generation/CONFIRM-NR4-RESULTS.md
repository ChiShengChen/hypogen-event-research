# Confirmation of Nr4 on a fresh cohort: results

Status: **run finished 2026-12-13.** The plan is [CONFIRM-NR4.md](CONFIRM-NR4.md), written before the cohort was drawn. Its hash, the prompts' hashes and the code hashes are in [`confirm-nr4-results/fresh-seal.json`](confirm-nr4-results/fresh-seal.json). The cohort was committed (`ef9ce2f`) seven seconds before the run was sealed. No rule, prompt or line of code changed after the first call. Production stays at #61.

## Result in brief

- **Primary, Nr4 vs N: confirmed.** On 48 events it had never seen, the patched card beats the native Terra card it started from: 0.94 under `sol` and 0.97 under Opus. It carries no untraceable number.
- **Secondary, Nr4 vs Ng: Nr4 ahead.** The defect list adds to a second pass with the same extra call under both judges. The two judges differ widely on how much: 0.65 under `sol`, 0.93 under Opus.
- **Secondary, Nr4 vs Nx: Nr4 ahead.** Against the single research-lead call it scores 0.64 under `sol` and 0.77 under Opus. Under `sol` the interval only just clears 0.5 and the sign test does not reach 0.05.
- **Cost:** US$23.01 against an estimate of US$18.5 and a cap of US$25.

The outcome is blind judge preference. It does not show that the research is better, and it does not switch production.

## Sample and completeness

- 48 events, one per issuer, from the 1,062 8-Ks filed 2026-12-05 to 2026-12-11. The builder examined 312 filings. No issuer overlaps the first cohort. The sealed cohort is in [cohort-fresh/](cohort-fresh/).
- Disclosure groups: agreements 12, leadership 12, other disclosures 12, financing 10, transactions 2.
- Backbone: Terra. 195 generation calls, 572 ballots. No ballot is pending.
- **One card is missing.** Terra returned an empty hypothesis twice for Nx on FR19. Nr4 vs Nx therefore has 47 pairs.
- Two Opus ballots failed with an API error on the first pass and were cast on the retry pass the plan allows.

## Scores

Win 1, tie 0.5, loss 0. The interval is a bootstrap over events.

| Comparison | Judge | Win / tie / loss | Score | 95% interval | Sign test | Verdict |
|---|---|---:|---:|---|---:|---|
| Nr4 vs N | `sol` | 44 / 2 / 2 | 0.94 | 0.86 to 0.99 | 3 × 10⁻¹¹ | above |
| Nr4 vs N | Opus | 46 / 1 / 1 | 0.97 | 0.92 to 1.00 | 7 × 10⁻¹³ | above |
| Nr4 vs Ng | `sol` | 25 / 12 / 11 | 0.65 | 0.53 to 0.76 | 0.029 (Holm 0.058) | above |
| Nr4 vs Ng | Opus | 43 / 3 / 2 | 0.93 | 0.85 to 0.98 | 6 × 10⁻¹¹ | above |
| Nr4 vs Nx | `sol` | 26 / 8 / 13 | 0.64 | 0.51 to 0.76 | 0.053 (Holm 0.058) | above |
| Nr4 vs Nx | Opus | 33 / 6 / 8 | 0.77 | 0.65 to 0.87 | 0.0001 | above |

The plan decides by the interval, so both secondary comparisons count as *Nr4 ahead*. Under `sol` they are thin: neither Holm-adjusted sign test is below 0.05.

**The two judges agree on direction, not on size.** On Nr4 vs N they give the same outcome for 45 of 48 events. On Nr4 vs Ng, `sol` calls 11 events a tie and 7 for Ng where Opus gives Nr4 the win. A result this dependent on the judge should not be read as a size.

By disclosure group under `sol`, Nr4 vs N scores between 0.88 (agreements) and 1.00 (financing).

## Other measures

| | N | Nr4 | Ng | Nx |
|---|---:|---:|---:|---:|
| cards delivered | 48 | 48 | 48 | 47 |
| untraceable numbers per card | 0.04 | 0 | 0 | 0 |
| median card length, characters | 595 | 899 | 818 | 640 |

- **Faithfulness:** two N cards carry an untraceable number and no Nr4 card does. Nr4 is not less faithful.
- **What the review listed:** `no_rival` on all 48 cards, `check_not_today` on 43, `trivial_prediction` on 38, `self_report_only` on 24, `unsupported_leap` on 22.
- **Patches:** all 48 cards were patched; none fell back to the draft.
- **Retries:** one, on FR34, where the first patch left a number the audit could not trace. It was a content refusal, not the timeout fault CONFIRM-NR4.md describes. Without that card the scores change by less than 0.02.
- **Length:** Nr4's card is half as long again as N's. Ng's is nearly as long as Nr4's and loses to it, so length alone does not explain the result, but it is not controlled.

## One case the plan did not cover

CONFIRM-NR4.md says what happens when N delivers no card. It does not say what happens when another arm does not. The code leaves such a pair out, and that is what the table reports for FR19. #72's rule would instead give the pair to the only delivered card. That would make Nr4 vs Nx 27 / 8 / 13 (0.65) under `sol` and 34 / 6 / 8 (0.77) under Opus. The verdicts are the same either way; the reported figure is the less favourable one for Nr4.

## Cost

| | Calls | US$ |
|---|---:|---:|
| Generation (N, Nr4, Ng, Nx) | 195 | 1.53 |
| `sol` ballots | 286 | 8.37 |
| Opus ballots | 286 | 13.09 |
| **Total** | 767 | **23.01** |

The estimate was US$18.5. The difference is the Opus ballots, which cost US$0.046 each against US$0.033 in the earlier runs the estimate was priced from. The Terra and `sol` calls ran on the Codex subscription, so their figures are API-equivalent.

## What this does and does not show

- **Shown:** on Terra, for one week of 8-Ks from issuers no version of the arm had seen, two judges prefer the review-and-patch card to the native card, to a generic second pass, and to the research-lead single call.
- **Not shown: better research.** The defect list names what these judges reward. Both judges use one prompt, so a second judge family checks family bias and not the rubric.
- **Not shown: other backbones.** Only Terra ran.
- **Not shown: outcomes.** Nothing is settled against filings. On dev72 the fixed decomposer could turn 14 of 48 Nr4 cards into a playbook, against 11 for N ([stance-dossier](../stance-dossier/README.md)).
- **Still missing for PROTOCOL's acceptance gate:** a human blind check.

## Files

- [`confirm-nr4-results/`](confirm-nr4-results/): `decision.json`, `summary.json`, `pairs.csv`, the seal and the presentation orders.
- Calls, cards and ballots: `output/economic-generation-eval/fresh-nr4/`.
