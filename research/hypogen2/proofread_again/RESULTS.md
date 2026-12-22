# Second test of the last look, on fresh events: results

Run on 2026-12-22. Protocol, inputs and code frozen and pushed at `c168d42` before the first call. All briefs were committed before reading (`79e5330`). Every listed error with its verdict is in `summary.json`; every prompt as sent is in `prompts.tar.xz`.

## Outcome

**By the rule fixed in advance, the pass is recommended for merging.** All three conditions hold.

| Condition | Needed | Result |
|---|---|---|
| Fewer passages with a confirmed material error | at least 3 | 33: from 37 to 4 |
| What is left, as a share of the old wordings | at most a quarter | 11% |
| Passages with none before and one after | at most 1 in 20 | 0 of 72 |

| Passages with | old wording | new wording |
|---|---|---|
| a confirmed material error | 37 | 4 |
| only a minor one | 14 | 4 |
| nothing that was confirmed | 21 | 64 |

The pass read 1,118 passages, corrected 72 in 21 of the 23 briefs and found nothing wrong in two. The readers listed 69 errors and the verifiers rejected one.

## Against the first version

The events differ, so this is no direct comparison.

| | first version | this version |
|---|---|---|
| Events / changed passages | 31 / 67 | 23 / 72 |
| Passages with a confirmed material error, old and new wording | 32 and 10 | 37 and 4 |
| Of the new ones, in passages that had none | 2 | 0 |
| Corrections refused by the program | 3 of 70 | 1 of 73 |

No reader found a new wording that takes an extreme for a condition. That was the commonest fault of the first version.

## Reading it

- **What it repairs.** Sorted by hand, the 37 old wordings are:
  - 20 with a condition, limit or range that does not fit its number, such as a middle value called the maximum;
  - 11 that set figures of different periods or bases against each other, such as a full year against one quarter;
  - 5 that credit a change to the wrong cause;
  - 1 that contradicts its own rule.
- **An example.** D04 set "break-even needs about 16 quarters" against "cash lasts about 7" and concluded that new money is needed. The seven quarters assume that losses stay as they are, the sixteen that they shrink. On the second path the cash is just enough, and the corrected passage says so.
- **The four that are left were there before.** The pass changed something else in the passage and did not see them (D02, D08, D12, G04).
- **21 of the 72 changes touch a passage in which the reader had found nothing wrong.** They mostly add the condition under which a number holds. None of them brought in an error that a reader found.
- **The one refusal was a mistake of the program**, and the brief says that the passage may be wrong. The calculation gives −13.68 million, the text rounds it to 「−1,370 萬」. The code was left as tested.
- The brief grows by 1%, from 9,814 to 9,909 characters. Figures without a stated origin rise from 108 to 117, because corrected passages carry new ones.

## What this cannot say

- **How much it misses.** Only changed passages were read. In the first test three material errors were in both versions because the pass had not noticed them.
- The measure was chosen after the first result, for the reasons in `PROTOCOL.md`. On it the first version would have failed as well, at 31% against a quarter.
- Writer, checker, readers and verifiers are Claude models. A blind spot they share stays unseen. Claude agents stand in for Codex.
- One brief and one check per event. A second check of the same brief finds partly different errors.
- No estimate is scored against what happened later.

## Notes on the run

- onsemi was taken out after the first freeze and before any call, because the example brief of this repository is about it. The test was frozen again without it.
- The writer of the second brief for G01 also opened the settings and the format checker of its own task, against its instructions. Both hold the format only, and both versions share that brief.
- `PROTOCOL.md` says that the ten errors of the first version had "mostly two causes". Those two account for five of the ten; `../proofread/RESULTS.md` lists the others.
- Every one of the 113 estimates could be worked out from the start, so the part of the pass that completes an estimate was never used. That was so in the first test too.

To recompute the results, check out `ff96db3`, copy `responses/*.json` to the work folder named in `run.py` as `<name>.response.json`, write each entry of `keys.json` there as `<name>.key`, and run `run.py summarize`.
