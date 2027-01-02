# Two-angle test: results

Run on 2026-12-22. Protocol, events and code frozen and pushed at `5ce2ac2` before the first collection. All briefs were committed before judging (`a55af99`). Decoded votes and errors are in `summary.json`; every prompt as sent is in `prompts.tar.xz`.

## Outcome

**By the rule fixed in advance, the change is recommended for merging.** It had to be preferred in three more events than the current version and could have at most one more material error. It is preferred in ten more and has the same number.

| Twelve new events | angles | other | Undecided | Same brief | Sign test |
|---|---|---|---|---|---|
| Against `current` (three questions) | 10 | 0 | 1 | 1 | p = 0.002 |
| Against `same` (six questions from the first side) | 8 | 2 | 1 | 1 | p = 0.11 |

| | current | same | angles |
|---|---|---|---|
| Distinct confirmed errors: material | 3 | not audited | 3 |
| Distinct confirmed errors: minor | 6 | not audited | 7 |
| Second-set questions asked / answered | – | 30 / 20 | 36 / 26 |
| Pages from the second set that no other search had opened | – | 10 | 26 |
| Pieces of evidence, twelve briefs | 79 | 106 | 119 |
| Model calls per brief, mean, with the first collection | 8.8 | 12.3 | 12.8 |
| Figures without a stated origin | 53 | 56 | 68 |
| Characters per brief, as read (min / mean / max) | 7,640 / 9,480 / 11,754 | 7,640 / 9,510 / 10,930 | 7,640 / 10,239 / 12,002 |

The auditors listed 32 errors and the verifier confirmed all; thirteen repeat the other auditor's finding. The first set was the same in all arms: 35 questions, 22 answered.

## Reading it

- **Every win rests on something the second set found.** In all ten events won against `current`, both judges name evidence that the opponent's questions brought in: orders in hand and deliveries of the last quarter (L02), tonnes actually mined (L03), the company's own revenue forecast (L04), total debt and falling same-store sales (L10), an earlier contract that did not lift revenue (L12).
- **The side matters, not only the number.** With the same budget the opponent opened 26 new pages and three more questions from the first side opened 10. The preference of 8 to 2 points the same way, but twelve events cannot settle it.
- **The first side still finds things the opponent misses.** Both losses to `same` come from its extra questions: audited revenue and working capital (L09), and the depreciation period in the company's own presentation (L11).
- **More evidence did not add errors that matter.** Two of the three material errors are in the same place in both arms (L08, L11).
- **The commonest material error is still a sentence that misstates an estimate.** In L11 both arms give the best case of all assumptions together as the result of one assumption. In L08 a loss that already contains depreciation has depreciation added to it.

## Where it found nothing

L08, 金居 (Taiwan), got nothing in any arm, so all three briefs are the same. The searchers did open the company's annual report, which has revenue, cash, share count and the expansion plan, but the page text shows no publication date and the product only accepts dated sources.

This is not one case. Of the 101 questions in the three arms, 33 went unanswered. In 13 of those the searcher had read an official page and left it out for want of a date: seven for 金居, three for Hanwha Ocean, one each for three others. In 17 a page could not be opened, mostly on the filing sites of exchanges in India, Japan, Korea and Taiwan. Both can be true of one question.

The rule protects tests on past events from later information. For an event that is analysed as it happens it only loses data.

## What follows

- For live events, accept official documents without a printed date, state the period they cover, and mark the date as unknown.
- A last pass that compares each sentence citing an estimate with the program's result.
- The figure checker missed a unit given once before a list, 「840,406 千美元：1 年內 151,602、1–3 年 578,285」, and listed a disclosed number as an assumption (L01).

## What this cannot say

- Twelve events, one brief per arm. Judges can see that `angles` has more evidence than `current`; against `same` the amounts are close and the lead is smaller.
- Generator, judges, auditors and verifier are Claude models; Claude agents stand in for Codex, whose own web search may reach other pages.
- No estimate is scored against what happened later.

## Notes on the run

- The runner first writes the second set's prompts before the first set is answered. Those six files were never sent; the prompts sent are the ones that list the first set's questions.
- One auditor did not start and was launched again. It had given no answer.
- `development.json` holds the questions from the one trial of the opponent's prompt, on the events of `../turning_point`.

To rerun, check out `a55af99`, with `main` at `3ff6f8a` in a second worktree.
