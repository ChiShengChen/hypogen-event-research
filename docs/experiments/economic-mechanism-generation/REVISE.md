# Review-and-patch on Terra: the native card revised against a defect list

Status: **development result, 2026-12-13. Not a confirmation.** Production stays at #61. The arm was tuned on the holdout's Terra ballots, then frozen and run once on 36 events it had not seen. Code: `research/economic_eval_revise.py` (arm Nr) and `research/economic_eval_revise_control.py` (control Ng).

## Result in brief

- **Nr beats the native Terra card on unseen events.** On 36 events, Nr scores 0.96 against N under the `sol` judge (33 wins, 3 ties, no loss) and 1.00 under the Opus judge (36 wins).
- **A defect list adds to a second pass.** Against a generic second pass with the same extra call (Ng), Nr scores 0.68 (21 wins, 7 ties, 8 losses; sign test p = 0.024).
- **Nr is not shown to beat the research-lead instruction.** Against Nx on dev72, Nr scores 0.60 (CI 0.42 to 0.79, p = 0.38).
- **The hypothesis itself rarely changes.** The patch adds a rival explanation, a threshold and a same-day check. In most pairs the judges describe the two mechanisms as the same.
- **A third version (Nr3) removed the untraceable numbers and scored lower.** It also asked each new threshold to be attributable to the event, and the judge then found the thresholds uncheckable. On the same 36 events Nr3 scores 0.72 against N and 0.54 against Ng.
- **A fourth version (Nr4) keeps version 2's score and leaves no untraceable number.** It is version 2's prompt with the flagged-number step and a rule that thresholds be checkable from filed documents. On the 36 events it scores 0.96 against N (33 wins, 3 ties, no loss). Head to head with version 2 it scores 0.57 (CI 0.43 to 0.71), so no difference in preference is shown. Nr4 is the arm to carry forward.
- **Nr4 also beats native Astra, by less.** On dev72's 24 events it scores 0.90 against native Astra (20 wins, 3 ties, 1 loss), where Terra scores 0.98. A retry fault probably inflates the Astra figure; the 14 cards it did not touch score 0.82.
- **The outcome is blind judge preference, and the defect list names what the judge rewards.** Scores this close to 1.0 show how readily these judges prefer the patched structure. They do not measure how much better the research is.

## Why this arm

The holdout ([HOLDOUT-RESULTS.md](HOLDOUT-RESULTS.md)) left Terra as the weakest backbone for every Hypogen arm:

| Terra, 48 holdout events | `sol` | Opus |
|---|---:|---:|
| Nx vs N | 0.56 | 0.64 |
| A1x vs N | 0.35 | — |
| A1x vs Nx | 0.35 | 0.24 |

I read the Terra ballots for Nx vs N where both judges agreed (12 for N, 23 for Nx). The reasons give one pattern for both arms:

| Card | Wins when | Loses when |
|---|---|---|
| N | the mechanism names a concrete operating step, and the prediction has a threshold the rival explanation would not meet | it names no rival explanation, and its check waits for filings that do not exist yet |
| Nx | it names the rival and a check that can start today | the mechanism turns broad, the prediction is nearly certain, or the same-day check is unrelated to the claim |

Nx fixes N's faults and often loses N's strengths. Nr therefore keeps N's card and repairs only what a review finds.

## The arm

Nr is N plus one call on the same backbone, at the same effort and with the same evidence.

1. **Draft.** The recorded N card, unchanged.
2. **Review.** The call lists the draft's defects from a fixed list of nine codes: `vague_mechanism`, `unsupported_leap`, `no_rival`, `trivial_prediction`, `self_report_only`, `wrong_metric`, `period_mismatch`, `check_not_today`, `unsupported_number`. The schema puts the list before the card fields.
3. **Patch.** The same call returns the card. Fields with no listed defect are copied from the draft. The rules say how to repair each defect, and forbid replacing a concrete statement with a general one.
4. **Refusals, in code.** A patch is refused when it blanks a field the draft had filled, or adds a number that the number audit (`economic_eval_audit.py`) cannot trace to the evidence. A refused patch gets one more attempt, then the draft is kept. With no defect listed, the draft is returned as it was, and the pair counts as a tie without ballots.

No refusal and no retry occurred in the 84 cards generated. The review listed `no_rival` on every card, and `trivial_prediction` and `check_not_today` on about nine in ten.

**Version 2.** The first 24 holdout events showed three faults in version 1's patches: a prediction replaced by "no prediction can be set", a threshold borrowed from an unrelated number, and a prediction more aggressive than the evidence supports. Version 2 forbids each, asks the same-day check for more than rereading the filing, and asks for consistent fields. Version 2 is the frozen arm.

## Runs

The judge prompt, the card projection, the two swapped ballots and the scoring rules are #72's, unchanged. Each pair's presentation order is sealed per study. Every run folder has a `revise-seal.json` with the prompt and code hashes.

### Tuning: holdout, Terra, `sol`

| Version | Commit | Events | Win / tie / loss | Score |
|---|---|---|---:|---:|
| 1 | `e0dbea0` | HO01–HO24 | 19 / 4 / 1 | 0.875 |
| 2 | `318ba56` | HO25–HO48 | 24 / 0 / 0 | 1.000 |

The two versions ran on different halves, so this table does not compare them. Both halves informed the design.

### First test: 36 unseen events, version 2

dev72 is #72's 24 events from 2024. dev is the sealed cohort's 12 development events from October to December 2026; only DEV01 had been run before, as a smoke test. I read no card or ballot from either set before freezing version 2.

| Nr vs N, Terra | `sol` win / tie / loss | `sol` score (95% CI) | Opus win / tie / loss | Opus score |
|---|---:|---:|---:|---:|
| dev72 (24) | 23 / 1 / 0 | 0.979 (0.938–1.000) | 24 / 0 / 0 | 1.000 |
| dev (12) | 10 / 2 / 0 | 0.917 (0.792–1.000) | 12 / 0 / 0 | 1.000 |
| pooled (36) | 33 / 3 / 0 | 0.958 (0.903–1.000) | 36 / 0 / 0 | 1.000 |

All three `sol` ties are split ballots: two pairs with one ballot each way, and one with a tie ballot and an Nr ballot. No pair had both ballots for N. The Opus ballots never split.

### Controls, `sol`

| Comparison | Events | Win / tie / loss | Score (95% CI) | Sign test p |
|---|---|---:|---:|---:|
| Nr vs Ng, dev72 | 24 | 14 / 4 / 6 | 0.667 (0.500–0.833) | 0.115 |
| Nr vs Ng, dev | 12 | 7 / 3 / 2 | 0.708 (0.500–0.917) | 0.180 |
| Nr vs Ng, pooled | 36 | 21 / 7 / 8 | 0.681 (0.542–0.806) | 0.024 |
| Nr vs Nx, dev72 | 24 | 13 / 3 / 8 | 0.604 (0.417–0.792) | 0.383 |

- **Ng** gets the same draft, inputs, extra call and refusals, with the instruction "review the draft and improve what needs improving". Ng vs N was not judged, so the share of Nr's gain that any second pass would bring is not measured.
- **Nx** cards are the ones recorded on dev72. One of Nr's 13 wins is operational: Nx delivered no card for N07.

### Other measures

| Terra, median or mean per card | N | Nr | Ng | Nx |
|---|---:|---:|---:|---:|
| Characters, dev72 / dev | 619 / 706 | 963 / 996 | 866 / 904 | 591 / — |
| Numbers with no source, dev72 / dev | 0.25 / 0.17 | 0.21 / 0.17 | 0.00 / 0.00 | 0.04 / — |
| Cost per call, US$ | 0.008–0.013 | 0.010 | 0.008 | — |
| Seconds per call | 16 | 25 | 19 | — |

- **Length.** Nr cards are about half as long again as N cards. Ng cards are nearly as long and still lose to Nr, so length alone does not explain Nr's score. It may explain part of it.
- **Numbers.** Nr keeps the draft's unsourced numbers. Ng removed all of them. The refusal rule only stops new ones.
- **Cost.** An Nr card costs the native call plus about US$0.010, and takes about 25 seconds longer.

## What the judges said

In the wins, both judges usually call the mechanisms the same and prefer Nr for three things: a named rival explanation, a comparison that separates it, and a first step that can be done today from filings already public.

The eight losses to Ng fall into three kinds:

- **Four: a comparison Nr added is faulted.** The judge names a threshold the hypothesis does not need (N02: acquisition spending must exceed debt repayment), a window that runs past the 180-day horizon (N09), a mechanism threshold that contradicts the prediction (N06), and a falsifier on a total that other things move (N23: the whole net interest margin).
- **Three: Ng's free rewrite is more precise.** It gives a clearer attribution (N21), adds the dilution effect (N22), or defines proceeds net of commissions (DEV12).
- **One: the event has no content.** DEV03 is an Item 7.01 notice with no identifiable event. Nr proposed a generic operating hypothesis; Ng said to read the full announcement first.

## Version 3 (Nr3): the numbers are fixed, the thresholds got worse

Nr3 (`research/economic_eval_revise_v3.py`, commit `88100b0`) is the same single extra call with three changes aimed at the two faults above:

1. **Flagged numbers.** The audit rule runs on the draft first. The numbers it cannot trace go into the prompt, each to be replaced by the evidence's figure, derived with the arithmetic written out, or removed. A card that still carries one is sent back once with the reason.
2. **Threshold tests.** Before the card, the schema asks three things of each threshold the patch adds or rewrites: what it asks beyond the mechanism's claim, what else moves the measure, and when the data is published. The rules then say to cut the extra requirement, to move to an item attributable to the event, and to stay inside the research horizon.
3. **One more defect code,** `loose_definition`, for a measure whose definition is left open.

The changes were written from Nr's losses on these 36 events, so this run is a regression check on tuning data, not a test.

| Terra, `sol`, 36 events | Nr version 2 | Nr3 |
|---|---:|---:|
| vs N: win / tie / loss | 33 / 3 / 0 | 23 / 6 / 7 |
| vs N: score (95% CI) | 0.958 (0.903–1.000) | 0.722 (0.583–0.847) |
| vs Ng: win / tie / loss | 21 / 7 / 8 | 15 / 9 / 12 |
| vs Ng: score (95% CI) | 0.681 (0.542–0.806) | 0.542 (0.403–0.681) |
| Untraceable numbers in the 36 cards | 7 | 0 |
| Median characters, dev72 / dev | 963 / 996 | 958 / 1,067 |
| Seconds per call | 25 | 36 |
| Cost per call, US$ | 0.010 | 0.015 |

By set, Nr3 against N is 14 / 4 / 6 on dev72 and 9 / 2 / 1 on dev; against Ng it is 9 / 6 / 9 and 6 / 3 / 3. Nr3 and Nr were not judged against each other.

**What went wrong.**

- **The attribution rule fired on every threshold.** All 54 listed tests named another driver. Every rewritten prediction therefore moved to an "attributable" item: the use of one financing's proceeds, the same batch of stores, the same subscribers, a bond matched to its asset and its swap.
- **Public filings do not report at that grain.** All 7 losses to N, and at least 9 of the 12 losses to Ng, say the key measure cannot be checked.
- **N06 and N23 show the trade directly.** Nr version 2 lost both to Ng for testing on the bank's total net interest margin. Nr3 lost both to N for replacing the total with a pairing nobody outside the bank can check. The judge prefers a confounded measure that can be checked to an attributable one that cannot.
- **The other two questions had no measured effect.** No test named an extra requirement (0 of 54).
- **A first wording failed before the run.** Asking "can the hypothesis hold while the threshold is missed" got the answer "possible" for almost every threshold, and the model replaced falsifiers with caveats. Four smoke cards showed this (`dev72-revise-v3-smoke`), and the question was reworded before the 36-event run.

**What worked.** The audit flagged 8 numbers in 6 drafts. Nr3 left none, with no retry and no fallback. The losses on those events cite attribution, not the numbers.

**What follows.** Keep the flagged-number step. Drop the attribution rule, and state the opposite constraint: a threshold must be checkable from documents that companies of this kind actually file. That is version 4, below.

## Version 4 (Nr4): version 2's score, without the untraceable numbers

Nr4 (`research/economic_eval_revise_v4.py`, commit `34ede82`) is built from version 2's prompt by insertion, so the rest stays word for word. The schema is version 2's. It changes two things:

1. **Nr3's flagged-number step,** unchanged.
2. **One added rule.** Every measure in the prediction and the invalidation must be obtainable from documents that companies of this kind file or publish. Where only non-public data would settle the question, the card uses the closest public measure and names its other drivers in the condition.

As with Nr3, both changes come from results on these 36 events, so this is a regression check, not a test.

| Terra, `sol`, 36 events | Win / tie / loss | Score (95% CI) | Sign test p |
|---|---:|---:|---:|
| Nr4 vs N, dev72 | 23 / 1 / 0 | 0.979 (0.938–1.000) | < 0.001 |
| Nr4 vs N, dev | 10 / 2 / 0 | 0.917 (0.792–1.000) | 0.002 |
| Nr4 vs N, pooled | 33 / 3 / 0 | 0.958 (0.903–1.000) | < 0.001 |
| Nr4 vs Nr version 2, dev72 | 10 / 6 / 8 | 0.542 (0.375–0.708) | 0.815 |
| Nr4 vs Nr version 2, dev | 5 / 5 / 2 | 0.625 (0.417–0.833) | 0.453 |
| Nr4 vs Nr version 2, pooled | 15 / 11 / 10 | 0.569 (0.431–0.708) | 0.424 |

| Per card | Nr version 2 | Nr4 |
|---|---:|---:|
| Untraceable numbers in the 36 cards | 7 | 0 |
| Retries, fallbacks | 0, 0 | 0, 0 |
| Median characters, dev72 / dev | 963 / 996 | 912 / 1,068 |
| Seconds per call | 25 | 28 |
| Cost per call, US$ | 0.010 | 0.011 |

- **Against N, Nr4 matches version 2 exactly:** 33 wins, 3 ties, no loss. The three ties are split ballots.
- **Against version 2, no difference is shown.** The score is above one half and the interval spans it.
- **The numbers are fixed.** The audit flagged 8 numbers in 6 drafts and Nr4 left none.
- **Nr4 was not judged against Ng, and not by the Opus judge.**

**What the judge said in the head-to-head.** The checkable-threshold rule trades one fault for another.

- **Where Nr4 wins,** the judge says version 2 asked for data that is not published and Nr4 uses a figure a filing reports. Examples are N06 (total funding cost and asset yield, not a bond matched to its asset), N14 (named acquisitions, not when talks began) and N02 (debt, cash and undrawn credit, not acquisition spending ranked against other uses).
- **Where Nr4 loses,** the public proxy is too coarse to separate the rival explanation. Examples are N09 and N12 (the direction of the cash balance), N13 (any share sale with positive net proceeds counts) and DEV12 (cash must rise, though normal investing can lower it).

## Nr4 on Astra

The frozen Nr4 prompt was run unchanged on Astra (`gpt-6.2-astra`) for dev72's 24 events, against the native Astra cards recorded in #72. No Astra result was used to write the prompt; the events were, through Terra.

| `sol`, dev72, 24 events | Win / tie / loss | Score (95% CI) | Untraceable numbers, N → Nr4 | Median characters, N → Nr4 |
|---|---:|---:|---:|---:|
| Terra | 23 / 1 / 0 | 0.979 (0.938–1.000) | 6 → 0 | 619 → 912 |
| Astra | 20 / 3 / 1 | 0.896 (0.792–0.979) | 10 → 0 | 664 → 923 |

- **Nr4 beats native Astra too, by a smaller margin.** Astra's drafts carry fewer defects: the review listed `trivial_prediction` on 9 of them against Terra's 20, and `check_not_today` on 13 against 23. One draft (N16) got no defect, stayed unchanged and counts as a tie without ballots.
- **The one loss is an event with no content.** N07's excerpt holds only the filing form and the forward-looking statement. The native card says to read the filing first. Nr4 assumed a payment obligation, and both ballots went to N.
- **The Astra score is probably too high.** Ten of the 24 review calls timed out at 360 seconds and were retried. Nr3's and Nr4's retry passes any failure reason to the model as `refused`, so those ten retries told the model its last card had been refused. The ten cards run about 120 characters longer than the others, and all ten won. The 14 single-attempt cards score 0.82 (10 / 3 / 1). A later version should pass only content refusals.
- **Not run:** the Opus judge, and Terra's Nr4 card against Astra's native card.

[REVISE-TABLE.md](REVISE-TABLE.md) gives these results with the prompts word for word and one row per event, in Traditional Chinese. [REVISE-TABLE-CARDS.md](REVISE-TABLE-CARDS.md) gives each event's question, evidence and the four cards.

## Limits

- **Judge preference only.** No outcome is scored. The defect list was written from the judges' own reasons, as the research-lead instruction was. A human blind check and an outcome measure are still missing.
- **Not a confirmation.** The 36 events are a first test of a frozen arm, not a preregistered one. The holdout was the tuning set, so it cannot confirm this arm.
- **dev72 is inside the training data.** Its events date from 2024. Both arms see the same evidence, and the 12 dev events from late 2026 point the same way.
- **Two backbones, one of them thinly.** Every version ran on Terra. Only Nr4 ran on Astra, on 24 events, with the retry fault described above.
- **Unequal compute.** Nr makes two calls, N one. Ng controls for this against Nr, not against N.
- **Judge tooling.** The Opus ballots ran on Claude Code 2.1.346; the holdout's ran on 2.1.337. The `claude` on this machine's PATH is 2.1.278, which refuses `claude-opus-5-5`, so the newer binary has to come first on PATH.

## Cost of this round

US$12.9 at the rates used in EVALUATION.md: US$1.4 for generation, US$8.4 for 286 `sol` ballots and US$3.1 for 72 Opus ballots. The Terra and `sol` calls ran on the Codex subscription.

The Nr3 round added US$4.9: US$0.65 for 40 generation calls, eight of them smoke calls, and US$4.2 for 144 `sol` ballots.

The Nr4 round added US$4.6: US$0.40 for 36 generation calls and US$4.2 for 144 `sol` ballots.

The Astra round added US$4.7: US$3.3 for 24 recorded review calls, about US$0.14 each, and US$1.35 for 46 `sol` ballots. The ten calls that timed out left no receipt and are not counted. The total is US$27.0.

## Next

1. **Confirm on a fresh cohort.** Preregister Nr4 vs N on Terra as the primary comparison, with Nr4 vs Ng and Nr4 vs Nx as secondary, on 8-Ks filed after 2026-12-04 from issuers not used before. Done on 2026-12-13: preregistered in [CONFIRM-NR4.md](CONFIRM-NR4.md), and the primary comparison is confirmed ([CONFIRM-NR4-RESULTS.md](CONFIRM-NR4-RESULTS.md)).
2. **Add a measure the instruction has not seen.** Run the stance-playbook decomposer on N and Nr cards and compare how many yield a signpost that XBRL can settle.
3. **Human blind check** of a sample of Nr vs N pairs.
4. **Fill Nr4's gaps on the development events:** judge it against Ng and with the Opus judge. Neither was run. Rerun the ten retried Astra cards with a retry that passes only content refusals.
5. **Sharpen the public proxy.** Nr4's losses to version 2 come from proxies too coarse to separate the rival. A rule could ask the card to pair the public measure with one more public figure that the rival explanation would move differently.

## Files

- [revise-results/](revise-results/): each run's `pairs.csv`, `summary.json` and seal.
- Cards, calls and ballots are in `output/economic-generation-eval/` under `holdout-revise-v1`, `holdout-revise-v2`, `dev72-revise-v2`, `dev-revise-v2`, the two `-control` folders, `dev72-revise-v3` and `dev-revise-v3` for Nr3, and `dev72-revise-v4` and `dev-revise-v4` for Nr4.

```bash
python -m research.economic_eval_revise generate --study dev72 --backbones Terra --output <output> --out <output>/dev72-revise-v2
python -m research.economic_eval_revise judge --study dev72 --backbones Terra --output <output> --out <output>/dev72-revise-v2 --judge sol
python -m research.economic_eval_revise report --study dev72 --backbones Terra --output <output> --out <output>/dev72-revise-v2 --judge cross
python -m research.economic_eval_revise_control generate --study dev72 --backbones Terra --output <output> --revise <output>/dev72-revise-v2 --out <output>/dev72-revise-v2-control
python -m research.economic_eval_revise_v3 generate --study dev72 --backbones Terra --output <output> --source <output>/dev72-revise-v2-control --out <output>/dev72-revise-v3
python -m research.economic_eval_revise_v3 judge --study dev72 --backbones Terra --pair Nr3vNg --output <output> --source <output>/dev72-revise-v2-control --out <output>/dev72-revise-v3
python -m research.economic_eval_revise_v4 generate --study dev72 --backbones Terra --output <output> --source <output>/dev72-revise-v2-control --out <output>/dev72-revise-v4
python -m research.economic_eval_revise_v4 judge --study dev72 --backbones Terra --pair Nr4vNr --output <output> --source <output>/dev72-revise-v2-control --out <output>/dev72-revise-v4
python -m pytest -q tests/test_economic_eval_revise.py tests/test_economic_eval_revise_control.py tests/test_economic_eval_revise_v3.py tests/test_economic_eval_revise_v4.py
```
