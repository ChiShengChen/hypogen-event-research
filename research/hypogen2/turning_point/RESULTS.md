# Turning-point test: results

Run on 2026-12-22. Protocol, events and code frozen and pushed at `7bcf146` before the first collection. All briefs were committed before judging (`c68ecb6`). Decoded votes and errors are in `summary.json`.

## Outcome

**By the rule fixed in advance, the change is not merged.** It had to be preferred in three more events than the current version and could have at most one more material error. It meets neither.

| Twelve new events | turning | current | Undecided |
|---|---|---|---|
| Preferred in both orders | 5 | 5 | 2 |
| Clearer about when to change one's mind (secondary) | 8 | 2 | 2 |

| | current | turning |
|---|---|---|
| Distinct confirmed errors: material | 2 | 4 |
| Distinct confirmed errors: minor | 6 | 8 |
| Estimates, all worked out | 60 | 54 |
| Figures without a stated origin | 24 | 42 |
| Characters per brief, as read (min / mean / max) | 7,847 / 9,291 / 10,680 | 7,766 / 8,870 / 9,782 |
| Questions asked / answered | 33 / 29 | 33 / 27 |

The auditors listed 25 errors and the verifier confirmed all; five repeat the other auditor's finding.

The code is kept on the branch `feat/turning-point`. This folder and three corrections to the figure checker are what goes to `main`.

## Reading it

- **What was found decided the vote, not the format.** Both arms asked 33 questions, but only 19 of the 49 pages they brought back are the same. In eight of the ten decided events the winner's stated reason rests on a document that only the winner had: brake plant utilisation (K02), the half-idle mill (K03), cash use of the last quarter (K05), the share count (K06), the cash flow statement (K08), the supplier's cut-back plant and near-empty cash (K09), last winter's loss (K11), the average price of a system (K01). Either brief would have gained from the other's documents.
- **"Holds whatever the assumptions do" can be false comfort.** The program calls 16 of 54 conclusions settled. In K10 the writer had set the lowest margin above the threshold, so the conclusion could not fail. The stamp is only as good as a range that the model chose itself.
- **More results from the program gave the prose more to contradict.** Three of the four material errors in the new arm, and one of the two in the current arm, are sentences that misstate what an estimate gives: "falls to near zero" where it falls by a third (K03), two conditions called jointly necessary where either is enough (K08). The material error of the last test was of this kind too.
- The search for gaps did go to the assumptions that could overturn a conclusion, as intended. It did not find more.

## What follows

- The next effort should again go into what the brief gets to read: more questions, asked from two different angles, since two sets of three questions overlapped so little.
- A last pass that compares each sentence citing an estimate with the program's result would address the most common material error.

## Corrections to the figure checker

Found in trials and in this run, and merged with this record because they concern the current version. Each rejected an input that the evidence does print:

- a loss in accountants' brackets, "($27) million";
- a scale given in a note such as 「（截至 6 月 30 日，千美元）」 or 「單位千美元」;
- a number in Chinese characters, 「訂購兩套」.

## What this cannot say

- Twelve events, one brief per arm. The arms searched separately, so five to five can hide an effect of the format in either direction.
- Several events are very small. For them "too small to matter" is a fair conclusion and leaves little to tell the briefs apart.
- Generator, judges, auditors and verifier are Claude models; Claude agents stand in for Codex. No estimate is scored against what happened later.
- One writer reported opening its own task's format list, which held a path and the names of the expected fields.

To rerun, check out `c68ecb6` on `feat/turning-point`, with `main` at `6d6589d` in a second worktree.
