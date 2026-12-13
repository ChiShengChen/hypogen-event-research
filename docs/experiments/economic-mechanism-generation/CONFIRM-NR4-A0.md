# Nr4 against the production top card (#61): supplement to the confirmation

Status: **written 2026-12-13, before any production card was generated for this cohort.** `research/economic_eval_fresh_a0.py` seals this file's SHA-256 in `fresh-a0-seal.json` and refuses to run if it changes. Production stays at #61.

## Why

[CONFIRM-NR4-RESULTS.md](CONFIRM-NR4-RESULTS.md) shows Nr4 ahead of the native Terra card, of a generic second pass and of the research-lead call. It does not compare Nr4 with what the product delivers today. The only evidence on that is indirect and from other events: in #72 the production top card scored 0.083 against native Terra (2 wins, 0 ties, 22 losses).

This supplement makes the comparison directly, on the same 48 events.

**What was already known when this was written:** every result in CONFIRM-NR4-RESULTS.md, including the Nr4 cards themselves. Nothing about production cards on these events: none exists yet.

## What is compared

| Arm | Calls | Source |
|---|---:|---|
| Nr4 | 2 | the cards recorded by the confirmation, copied unchanged |
| A0 | 1 | #61's generator, validation, shortlist and first selection, run by the unchanged harness (`economic_eval.generate_one`), as in dev72 |

- **Cohort and backbone:** the sealed fresh cohort ([cohort-fresh/](cohort-fresh/)), Terra, medium effort, no tools, up to 2 attempts.
- **A0 is the production card as it is.** The selection and repair variants tried on dev72 (S1, S2) are not applied. They are not in the product.
- **Judges:** `sol` and Opus, with #72's judge prompt, card projection and scoring: two ballots per pair with the positions swapped, in a sealed random order (`econgen-order-fresh-nr4-a0`).

## Scoring

- **Delivery rule, #72's:** when only one arm delivers a card, that arm wins without ballots; when neither does, it is a tie. A0 goes through #61's validation and can end with no card. An event whose A0 job has not finished is pending, not a loss.
- **Score:** win 1, tie 0.5, loss 0, averaged over events, with a 95% bootstrap interval over events and an exact sign test.
- **Verdict per judge:** *above* when the interval lies above 0.5, *below* when it lies below, otherwise *inconclusive*.
- **Valid pairs only:** the same score on the events where both arms delivered a card, reported beside the main one. If the two differ in verdict, the write-up says so first.

## Outcome labels

| Outcome | Condition |
|---|---|
| Nr4 ahead of production | *above* under both judges |
| Nr4 behind production | *below* under both judges |
| Judges disagree | *above* under one, *below* under the other |
| No detectable difference | otherwise |

This is one comparison with its own label. It does not change the decision recorded in CONFIRM-NR4-RESULTS.md.

Also reported, without a rule: how many A0 cards were delivered and from which field, the untraceable numbers per card, card length, and generation cost per event for each arm.

## Merge gate for the pull request

Pull request #86 carries this work. Its merge was made conditional on this run showing no problem. Set here, before the run, that means both of:

1. the run completes: no comparison is marked incomplete (more than 10% of events pending after one retry pass), and the seals hold;
2. Nr4 is not *below* A0 under either judge.

The gate does not ask Nr4 to win. The pull request changes no product code, so an inconclusive result is no reason to hold back the record. A *below* under either judge would mean the arm this work proposes is worse than the product, and the merge waits.

## Budget and stopping rule

Priced from earlier Terra receipts for A0 and from the confirmation's own ballots:

| Step | Estimate (US$) | Cumulative |
|---|---:|---:|
| Generate A0 | 0.8 | 0.8 |
| Nr4 vs A0: `sol` | 2.8 | 3.7 |
| Nr4 vs A0: Opus | 4.4 | 8.0 |

**Cap: US$9**, including everything already spent in the run folder. A step whose estimate would pass the cap does not start.

## Non-claims and known threats

- **Judge preference only.** The defect list behind Nr4 names what these judges reward. Production cards were never written to that list.
- **Unequal form.** On dev72 most production first choices came from a field that leaves three of the seven judged fields empty. The judges see only filled fields, so part of any gap can be completeness and length, not the hypothesis.
- **Non-delivery counts.** Under the delivery rule a production job that fails validation is a loss. The valid-pairs score separates this.
- **Chosen after the fact.** This comparison was added after the confirmation's results were known. It is preregistered as a supplement, not as part of that plan.
- **One backbone, one week of filings, 48 events.**

## Outputs

`output/economic-generation-eval/fresh-nr4-a0/`: calls, cards, `fresh-a0-seal.json`, `orders.json`, and `report/` with `pairs.csv`, `summary.json` and `decision.json`.

```bash
python -m research.economic_eval_fresh_a0 plan
python -m research.economic_eval_fresh_a0 generate
python -m research.economic_eval_fresh_a0 judge --judge sol      # then opus
python -m research.economic_eval_fresh_a0 report
python -m pytest -q tests/test_economic_eval_fresh_a0.py
```
