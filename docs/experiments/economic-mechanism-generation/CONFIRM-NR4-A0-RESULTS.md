# Nr4 against the production top card (#61): results

Status: **run finished 2026-12-13.** The plan is [CONFIRM-NR4-A0.md](CONFIRM-NR4-A0.md), committed (`60d65f6`) before any production card was generated for this cohort. Its hash and the code hashes are in [`confirm-nr4-a0-results/fresh-a0-seal.json`](confirm-nr4-a0-results/fresh-a0-seal.json). Nothing changed after the first call. Production stays at #61.

## Result in brief

- **Nr4 is ahead of the production top card under both judges:** 0.94 under `sol` and 0.99 under Opus, on the 48 events of the fresh cohort.
- **The two cards are not the same kind of object.** Every production card fills four of the seven judged fields and has a median of 266 characters. Every Nr4 card fills all seven and has a median of 899. The judges see only filled fields. This run cannot say how much of the gap is the hypothesis and how much is the missing fields.
- **Cost per event is the same:** US$0.019 for Nr4 (two calls) and US$0.017 for production (one larger call).
- **Merge gate:** passed. The run is complete and Nr4 is not below production under either judge.

## Scores

Win 1, tie 0.5, loss 0, with #72's delivery rule. The interval is a bootstrap over events.

| Scope | Judge | Events | Win / tie / loss | Score | 95% interval | Verdict |
|---|---|---:|---:|---:|---|---|
| All events | `sol` | 48 | 43 / 4 / 1 | 0.94 | 0.88 to 0.99 | above |
| All events | Opus | 48 | 47 / 1 / 0 | 0.99 | 0.97 to 1.00 | above |
| Both cards delivered | `sol` | 45 | 40 / 4 / 1 | 0.93 | 0.87 to 0.99 | above |
| Both cards delivered | Opus | 45 | 44 / 1 / 0 | 0.99 | 0.97 to 1.00 | above |

The delivery rule changes nothing: the verdicts are the same on the 45 events where both arms delivered. The two judges give the same outcome on 44 of 48 events. On the one event `sol` gives to production, Opus gives Nr4.

## The production cards

| | Nr4 | A0 (production) |
|---|---:|---:|
| cards delivered, of 48 | 48 | 45 |
| fields filled, of 7 | 7 on every card | 4 on every card |
| median length, characters | 899 | 266 |
| untraceable numbers per card | 0 | 0 |
| generation cost per event (US$) | 0.019 | 0.017 |

- **Three production jobs delivered nothing.** #61's validation refused both attempts on FR15, FR19 and FR20 with the same reason: the model did not give one bull and one bear hypothesis.
- **All 45 delivered cards come from `hypotheses`.** That field has no `financial_effect`, `baseline` or `public_check`. EVALUATION.md found the same on dev72.

## What this does and does not show

- **Shown:** on these 48 events, two judges prefer the Nr4 card to the card the product puts first today, at the same generation cost.
- **Not shown: that the hypothesis is better.** A seven-field card is set against a four-field one. On dev72, choosing a complete production card instead (S1) left its score against the native card where it was, 0.17 against 0.18, so missing fields were not the whole story there. That was a different comparison on different events, and this run did not repeat it.
- **Not shown: anything about the rest of the product.** A0 here is the top card only. The report, the shortlist, the financial bridge and the citation checks are not compared.
- **As before:** judge preference only, a defect list that names what the judges reward, one backbone, one week of filings.

## Cost

| | Calls | US$ |
|---|---:|---:|
| Generation (A0) | 51 | 0.83 |
| `sol` ballots | 90 | 2.64 |
| Opus ballots | 90 | 3.93 |
| **Total** | 231 | **7.39** |

The estimate was US$8.0 and the cap US$9. Fewer ballots were needed because three pairs had only one card.

## Files

- [`confirm-nr4-a0-results/`](confirm-nr4-a0-results/): `decision.json`, `summary.json`, `pairs.csv`, the seal and the presentation orders.
- Calls, cards and ballots: `output/economic-generation-eval/fresh-nr4-a0/`.
