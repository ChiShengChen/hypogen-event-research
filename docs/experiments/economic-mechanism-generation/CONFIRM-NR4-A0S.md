# Form control: Nr4 against the product's first complete card

Status: **written 2026-12-13, before any ballot of this comparison was cast.** `research/economic_eval_fresh_a0s.py` seals this file's SHA-256 in `fresh-a0s-seal.json` and refuses to run if it changes. Production stays at #61.

## Why

[CONFIRM-NR4-A0-RESULTS.md](CONFIRM-NR4-A0-RESULTS.md) shows Nr4 ahead of the production top card, and says the run cannot separate the hypothesis from the form: every production card filled four of the seven judged fields, every Nr4 card seven. This control asks the narrower question it left open. Where the product's own shortlist holds a card with all seven fields, does Nr4 still beat it?

## What is compared

- **Nr4:** the cards the confirmation recorded, unchanged.
- **A0s:** dev72's S1 rule (`economic_eval_derived.complete_first`), unchanged, applied to the shortlists the A0 run recorded. It keeps the first candidate, in the shortlist's own order, whose seven judged fields are all filled. If there is none, it keeps #61's first selection. No card is rewritten and no generation call is made.

**What was already known when this was written.** Counted from the recorded shortlists, without reading the cards:

| Production shortlist, of 48 events | Count |
|---|---:|
| holds a complete card, which A0s selects | 15 |
| holds none, so A0s is the same card as A0 | 30 |
| no card delivered | 3 |

Also known: the A0 run's outcome for every event. Not known: how any complete production card fares against Nr4.

## Ballots

- **New ballots only for the 15 events where A0s differs from A0,** under `sol` and Opus, with #72's judge prompt, card projection and scoring, in a sealed random order (`econgen-order-fresh-nr4-a0s`).
- **The other 33 events carry the A0 run's outcome.** In 30 the pair is the very pair that run judged. In 3 production delivered no card, and #72's delivery rule gave them to Nr4.

## What is reported

1. **The 15 complete-card pairs. This is the result.** Score, 95% bootstrap interval, exact sign test, and a verdict per judge: *above*, *below* or *inconclusive*, as before.
2. **The same 15 events against the four-field card,** from the A0 run, so the change that completing the card makes can be read off.
3. **All 48 events,** for the record. It is mostly a repeat of the A0 run and decides nothing.

| Label, on the 15 pairs | Condition |
|---|---|
| Nr4 ahead of complete production cards | *above* under both judges |
| Nr4 behind | *below* under both judges |
| Judges disagree | *above* under one, *below* under the other |
| No detectable difference | otherwise |

## Limits known in advance

- **15 pairs is few.** A true score near 0.7 would probably come out inconclusive. Only a large gap can be shown.
- **The 15 are not a random sample.** They are the events where the product happened to produce a complete scenario card. Their events may differ from the rest.
- **A0s is not the product.** The product shows #61's first selection. A0s shows what the product's own candidates could offer under a different selection rule.
- **Still judge preference,** and Nr4's defect list names what these judges reward.

## Budget

15 pairs, 2 ballots each, 2 judges: 60 ballots, about US$2.3 at the confirmation's cost per ballot. **Cap: US$3**, including anything already spent in the run folder. A step whose estimate would pass the cap does not start.

## Outputs

`output/economic-generation-eval/fresh-nr4-a0s/`: cards, ballots, `fresh-a0s-seal.json`, `orders.json`, and `report/`.

```bash
python -m research.economic_eval_fresh_a0s plan
python -m research.economic_eval_fresh_a0s derive
python -m research.economic_eval_fresh_a0s judge --judge sol      # then opus
python -m research.economic_eval_fresh_a0s report
python -m pytest -q tests/test_economic_eval_fresh_a0s.py
```
