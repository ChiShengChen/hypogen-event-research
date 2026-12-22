# Estimate-format test: results

Run on 2026-12-22. Protocol in `PROTOCOL.md`, frozen and pushed at `98bf7f2` before the first call. All briefs were committed before judging (`a9c1250`). Decoded votes and errors are in `summary.json`.

## Outcome

**By the rule fixed in advance, the new format becomes the format of the long brief.** It makes it easier to tell estimates from disclosures and costs no measurable quality. It is not a gain in quality.

| Twelve events | estimates | current | Undecided |
|---|---|---|---|
| Preferred in both orders | 4 | 3 | 5 |
| Easier to tell disclosed from estimated | 12 | 0 | 0 |

Exact two-sided sign test on preference: p = 1.

| | current | estimates |
|---|---|---|
| Distinct confirmed errors: material | 1 | 1 |
| Distinct confirmed errors: minor | 6 | 8 |
| Figures without a stated origin (counted by the program) | 54 | 28 |
| Characters per brief, as read (min / mean / max) | 7,363 / 8,380 / 9,922 | 8,449 / 9,496 / 10,385 |

The auditors listed 26 errors and the verifier confirmed all of them; ten repeat the other auditor's finding. The longer brief won four of the seven decided events.

All 59 estimates could be worked out. Of the 112 inputs the model called disclosed, the program found 107 in the cited evidence. The five it refused were its own mistake (below).

## Reading it

- **Where the new format won, it sized the event itself.** In H02, H03, H05 and H07 the judges preferred an amount with stated assumptions over a brief that explained the mechanism and stopped at "not disclosed".
- **Where it did not win, several estimates hung on one unsupported assumption**: "four times", "50% is incremental", "revenue is twice the investment". In six briefs three or more estimates share their decisive assumption. The format won none of those six (three lost, three undecided) and lost none of the other six (four won, two undecided). I noticed this after decoding, so it is a lead, not a finding.
- **The one material error in the new arm is prose arguing with the program.** H01 writes the low end of S2 as −10 million; the program's own range starts at −20 million. The check then in use let it pass, because the figure stood after an equals sign.
- The material error in the current arm is the one already found in `../brief_refine` (H06): an assumption whose stated reason points the wrong way.

## Changed after the test

The judged briefs are unaffected. These changes are covered by unit tests, not by a new blind test.

- Five balance-sheet figures in H11 were called undisclosed although the evidence prints them: the scale stood once in a heading, 「（千美元）」, or after the second of two numbers. Both are now read. All five pass.
- A figure after an equals sign counts as worked out from an estimate only if the working uses that estimate's result. The H01 error is now listed for the reader.
- Estimates that share their decisive assumption are named at the top of the section.
- One sentence was added to the instruction: a figure from the announcement itself is cited as 「公告」. Without it, a brief written from pasted text alone had no way to call anything disclosed. Tried on two such texts; every input was found in the announcement.

## What this cannot say

- Twelve events, used in two earlier tests, and I had read their errors before writing the instruction.
- The clarity question favours the more visibly structured brief.
- "Disclosed" means that the quoted passage and the number are in the cited evidence. It does not catch a wrong metric or period, or a passage quoted out of a denial: H12 cites "the four agreements total about $950 million" from a sentence saying that this source is not that announcement.
- Generator, judges, auditors and verifier are Claude models; Claude agents stand in for Codex. No estimate is scored against what happened later.
- Two agents reported looking at more than their own task file: a writer read the format checker and an empty list, an auditor listed file names. Neither shows which arm is which.

To rerun, check out `a9c1250`: `run.py` refuses to run once the product files it was frozen with have changed.
