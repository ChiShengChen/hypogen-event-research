# Does a last look at the figures remove errors from the long brief?

Written 2026-12-22. Frozen with code hashes and inputs before the first call.

## Question

The model writes the text and the formulas of a brief in one go. It quotes the results of its estimates before the program has worked them out. In the last four tests the commonest error that changes a conclusion was a sentence of this kind: a condition that does not fit its number, such as "if the margin reaches its high value" next to a result that needs every assumption at its best.

The new pass comes last. The program hands the model the results, what each assumption does by itself, the evidence, and every passage with a figure. The model returns only the passages that are wrong, each with a reason and a corrected text, and completes an estimate that could not be worked out. The program puts a correction in place only if it keeps its label and evidence numbers and every new figure can be traced: to the evidence, to an estimate, or to a calculation that is written out and comes out right. Other corrections are not used, and the brief says what may be wrong.

| Version | What it is |
|---|---|
| **current** | the brief as `main` at `8c2d2d1` ends it: draft, second search, rewrite |
| **checked** | the same brief after the new pass |

Both versions of an event come from the same rewrite, so they differ only where the pass changed something.

## Material

31 recorded events: every event of `../turning_point`, `../two_angles`, `../undated` and `../deep_brief_split` that was not used while the pass was built. The evidence and the draft are the recorded ones. **The rewrite is written afresh**, from the prompt that the product sends, so the texts are new. For four events the rebuilt prompt was compared with the recorded one: they are identical but for the names of the documents.

No web access is needed. Every model call is answered by a Claude agent and passed through the product code: `sonnet` writes and checks, `opus` judges, audits and verifies. One answer per call, no redraws.

## How the pass was built

It was tried on 19 recorded briefs of 17 other events, 13 of them with 15 known material errors. Looking only at passages that cite an estimate found 9 of the 15. Looking at every passage with a figure found 13, with about as many corrections in all (51 against 47). The wider form was chosen. In a second run on six of these briefs one error found before was missed.

## Outcomes, fixed in advance

1. **Changed passages.** Two judges see each changed passage in both wordings, without being told which is which, in opposite order, with the evidence and the worked-out estimates. They say which is more accurate, and for each wording whether it has an error that would change a conclusion or a size. A result needs both judges.
2. **Whole briefs.** The briefs are read by auditors against their evidence, unlabelled. The two versions of an event go to different auditors, so a sentence that both share is read twice. An error counts for every version that contains the sentence. A third agent marks each listed error `material`, `minor` or `rejected`. The same error found twice counts once.
3. **Counts by the program:** corrections made and refused, figures without a stated origin, length.

## Decision rule

The pass is recommended for merging only if all three hold:

- both judges prefer the new wording at least three times as often as both prefer the old one;
- at most one changed passage in twenty gets an error that changes a conclusion, by both judges, where the old wording had none;
- `checked` has at least three fewer distinct confirmed material errors than `current`.

Otherwise it stays out of `main` and the result is recorded.

## Known weaknesses

- The texts are new, the events are not. I had read the errors listed for four of them (H01, H06, K10, K11) before writing the instruction. It names no event and uses no example from them.
- The same kind of model writes, checks, judges and audits. A blind spot they share stays unseen.
- The new wording is often longer and shows its working, so judges may guess which one is new.
- One rewrite and one check per event. A second check of the same brief would find partly different errors.
- Claude agents stand in for Codex. No estimate is scored against what happens later.
- Both versions are printed by this branch, which also lists what every assumption does by itself. `main` lists only the strongest one.

## Size

About 90 agent calls: 31 briefs, 31 checks, 12 for judging, 11 for auditing, about 5 for verifying.
