# Form control: Nr4 against the product's first complete card: results

Status: **run finished 2026-12-13.** The plan is [CONFIRM-NR4-A0S.md](CONFIRM-NR4-A0S.md), committed (`9fd2d74`) before any ballot of this comparison was cast. Its hash and the code hashes are in [`confirm-nr4-a0s-results/fresh-a0s-seal.json`](confirm-nr4-a0s-results/fresh-a0s-seal.json). Production stays at #61.

## Result in brief

- **Missing fields do not explain the gap.** On the 15 events where the product's shortlist holds a card with all seven fields, Nr4 still beats that card: 0.90 under `sol` and 0.93 under Opus. Against the four-field card on the same 15 events the scores were 0.93 and 0.97.
- **The complete production card is still short.** Its median is 296 characters, against 264 for the four-field card and 1,021 for Nr4 on these events. This control equalises which fields are filled. It does not equalise how much each field says.
- **15 pairs, not chosen at random.** They are the events where the product happened to write a complete scenario card.

## Scores on the 15 complete-card pairs

| Judge | Win / tie / loss | Score | 95% interval | Sign test | Verdict | Same events, four-field card |
|---|---:|---:|---|---:|---|---:|
| `sol` | 13 / 1 / 1 | 0.90 | 0.73 to 1.00 | 0.002 | above | 0.93 |
| Opus | 13 / 2 / 0 | 0.93 | 0.83 to 1.00 | 0.0002 | above | 0.97 |

Label, by the plan: **Nr4 ahead of complete production cards.** The two judges agree on 12 of the 15 pairs. The one pair `sol` gives to the production card, Opus calls a tie.

For the record, all 48 events with the other 33 outcomes carried over from the A0 run: 0.93 under `sol` (43 / 3 / 2) and 0.98 under Opus (46 / 2 / 0). This mostly repeats that run and decides nothing.

## The cards

| On the 15 events | Nr4 | A0s (complete) | A0 (four fields) |
|---|---:|---:|---:|
| fields filled, of 7 | 7 | 7 | 4 |
| median length, characters | 1,021 | 296 | 264 |

All 15 complete cards come from the product's `stance_cases`. Filling three more fields added about 30 characters, so each field of a complete production card holds roughly 40 characters, against roughly 145 in an Nr4 card.

## What this does and does not show

- **Shown:** the earlier gap was not an artefact of three empty fields. Giving the product its own complete card moves the score by about 0.03 under each judge.
- **Not shown: that length and detail are not the cause.** The judges are told not to reward length. Nothing here tests whether they comply, and a terse card may also simply say less that can be checked.
- **Not shown: anything on the other 30 events,** where the product has no complete card to offer.
- **As before:** judge preference only, a defect list that names what the judges reward, one backbone, one week of filings.

A control that would separate detail from the hypothesis is a production card expanded to Nr4's length without changing its mechanism. That needs a generation call and is a new arm. It is not run here.

## Cost

60 ballots, US$2.26, against an estimate of US$2.25 and a cap of US$3. No generation call.

## Files

- [`confirm-nr4-a0s-results/`](confirm-nr4-a0s-results/): `decision.json`, `summary.json`, `pairs.csv`, the seal and the presentation orders.
- Cards and ballots: `output/economic-generation-eval/fresh-nr4-a0s/`.
