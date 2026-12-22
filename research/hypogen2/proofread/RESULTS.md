# A last look at the figures, first version: results

Run on 2026-12-22. Protocol, inputs and code frozen and pushed at `50a1569` before the first call. All briefs were committed before judging (`85c06cd`). Decoded votes and errors are in `summary.json`; every prompt as sent is in `prompts.tar.xz`.

## Outcome

**By the rule fixed in advance, this version is not recommended for merging.** Two of the three conditions hold and the third does not. A corrected version was tested on other events: [`../proofread_again`](../proofread_again/RESULTS.md).

| Condition | Needed | Result | |
|---|---|---|---|
| Both judges prefer the new wording, against both preferring the old | at least 3 to 1 | 66 to 1 | holds |
| Changed passages that gain an error which changes a conclusion, by both judges | at most 1 in 20 | 1 of 67 | holds |
| Distinct confirmed material errors in whole briefs | at least 3 fewer | 6 with the pass, 6 without | **fails** |

| | current | checked |
|---|---|---|
| Distinct confirmed errors: material | 6 | 6 |
| Distinct confirmed errors: minor | 18 | 14 |
| Figures without a stated origin | 129 | 148 |
| Characters per brief, mean | 9,811 | 9,877 |
| Estimates worked out | 154 of 154 | 154 of 154 |

The pass read 1,410 passages, corrected 67 in 27 of the 31 briefs and found nothing wrong in four. The auditors listed 32 errors and the verifier rejected none; five repeat another finding.

## Reading it

- **It removed three material errors and put three others in their place, in the same three briefs.**
  - K10 and L10: the pass was given the assumptions that meet in the lowest or highest result. It wrote that the result changes sign only if all of them hold, where fewer are enough. For K10 two of five do.
  - L07: it raised a limit from 32 to 128 billion won, since a yearly figure had been compared with a quarter. The program refused that correction because it could not trace the 128 billion, but used the sentence that relied on it: "even at its highest, 43.7 billion, it does not reach the line". The line was still 32.
- **The three refusals were all mistakes of the program.** "5% of 25,604", "700 × 0.6 to 0.83" and 13,954 written as 「1 兆 3,954 億」 were not recognised as calculations.
- **The other three material errors are in both versions.** The pass did not notice them (H02, L06, K05).

## Why the two measures disagree

The judges saw both wordings side by side, the auditors read whole briefs. To find out which was right, each of the 67 passages was afterwards read by itself: one wording, inside its brief, by a reader who was not told that there is another (`reread.py`, `reread.json`). A verifier marked what the readers listed.

| Passages with | old wording | new wording |
|---|---|---|
| a confirmed material error | 32 | 10 |
| only a minor one | 22 | 5 |

- **The auditors of whole briefs see little.** They had listed 3 of these 32 and 3 of these 10.
- **The pair judges see what was repaired, not what was broken.** They preferred the new wording in all ten cases in which it was wrong, and called it wrong in none.
- Eight of the ten passages had a material error before as well. Two had none (H10, L10).
- Four of the ten take an extreme for a condition, and one is half a correction. In one the sentence after a corrected number was left as it was (H01). The other four state a limit or a ratio that does not hold: one lost the word "clearly" (H10), one changed a numerator but not its denominator (K06), and two set a limit that decides nothing (L10).

So the pass did help, by far more than three errors. This reading was made after the decision and does not change it.

## What cannot be said

- The reader of a single passage knows where to look. These are not error rates of whole briefs.
- Generator, checker, judges, auditors and verifiers are Claude models. Claude agents stand in for Codex.
- No estimate is scored against what happened later.

## Notes on the run

- One writer did not start because of a limit on background tasks and was launched again. It had given no answer.
- The protocol planned 12 files for judging. There were ten, since four briefs were not changed.

To recompute the results, check out `ae013b8`, copy `responses/*.json` to the work folder named in `run.py` as `<name>.response.json`, write each entry of `keys.json` there as `<name>.key`, and run the stages `summarize` of `run.py` and `reread.py`.
