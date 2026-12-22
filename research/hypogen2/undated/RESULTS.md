# Official documents without a date: results

Run on 2026-12-22. Protocol, events and code frozen and pushed at `aa6b038` before the first collection. All briefs were committed before judging (`185fd96`). Decoded votes and errors are in `summary.json`; every prompt as sent is in `prompts.tar.xz`.

## Outcome

**By the rule fixed in advance, the change is recommended for merging.** It had to be preferred in three more events than the current version and could have at most one more material error. It is preferred in seven more and has one fewer.

| Preference | undated | current | Undecided | Sign test |
|---|---|---|---|---|
| Twelve new events | 8 | 1 | 3 | p = 0.04 |
| Taiwan (six) | 5 | 0 | 1 | |
| Japan, South Korea, Europe (six) | 3 | 1 | 2 | |

| | current | undated |
|---|---|---|
| Distinct confirmed errors: material | 4 | 3 |
| Distinct confirmed errors: minor | 9 | 6 |
| Questions asked / a source came back | 72 / 38 | 71 / 47 |
| Of those, sources without a single figure | 11 | 11 |
| Pieces of evidence, twelve briefs | 94 | 126 |
| Of those, undated | 0 | 40, from 23 documents |
| Model calls per brief, mean, after the first collection | 9.8 | 9.9 |
| Estimates worked out | 59 of 60 | 60 of 60 |
| Figures without a stated origin | 57 | 40 |
| Characters per brief, as read (min / mean / max) | 5,540 / 8,384 / 11,388 | 7,475 / 9,071 / 10,695 |

The auditors listed 39 errors and the verifier rejected three. Of the 36 confirmed, 14 repeat another finding.

## Reading it

- **Five wins rest on an undated document, by the word of both judges.** Quarterly statements that show the margin recovering through the year (M02 緯創). A monthly release with November revenue and the schedule of the new plant (M03 竣邦). The company's list of board decisions, which ties the event to a plant abroad (M04 允強). The exchange's data page with the buyer's own revenue, profit and share count (M06 裕慶). An annual report with the acquired business shown for a full year (M11 Vossloh).
- **Three wins cannot be credited to the change.** For M05 and M10 neither judge names a piece of evidence. In M09 there is no undated document at all; the winner's second search found dated ones that the other's did not. The one loss, M12, has none either. Without M09 and M12 the count is 7 to 0 with three undecided.
- **In Taiwan the current rule often leaves nothing.** For M04, M05 and M06 the second search came back empty in `current`, so its brief rests on the announcement and one page that has nothing to do with the event or was not opened.
- **No undated document was passed off as current.** One confirmed error, a minor one, comes from the new rule: M03 cites a list of news items without saying which months it covers. Three listed errors of this kind were rejected.
- **The commonest material error is still a sentence about an estimate.** M02 `undated` says that either assumption alone turns the result; by its own formula it takes both. M07 `undated` reads into a remainder what the formula cannot contain. M03 `current` sets a full year against nine months. M10 `current` quotes the result of an estimate that could not be worked out, because an input is missing from its list.
- **The figure checker made two of the six minor errors in `undated`.** It listed disclosed inputs as assumptions because it could not read 「3 兆 8,670 億」 (M09) and 「540억 원」 (M10). Fixed on this branch after the test. Over the 84 recorded briefs of the last three tests it now reads all 392 disclosed inputs, against 385 before, and lists 78 figures as not found, against 132. The same inputs made ten to ten thousand times larger or smaller are all refused.

## What it still does not find

Dates are no longer the main obstacle. In `undated` 24 questions went unanswered, and in 16 of those the searcher could not open a page: a robot check on 萬海's site (five), refusals by the filing sites of Korea, Japan and Taiwan, or a failed download. In `current` 34 went unanswered; in seven of them the searcher left out a page at least partly for want of a date.

A source coming back is not an answer. In both arms 11 of the questions counted as answered brought back only pages without a figure, mostly an index page or a title whose document was not opened. NITTOKU (M08) is the plainest case: its news pages only point to a PDF, and the PDF is on a host outside the allowed domains.

## What follows

- A last pass that compares each sentence citing an estimate with the program's result, and repairs an estimate that cannot be worked out.
- Do not count an index page or an unopened document as an answer, and allow the hosts that carry a company's filings.

## What this cannot say

- Twelve events, one brief per arm, chosen where dates are often missing. The result does not carry over to American issuers.
- Judges can see that `undated` has more evidence, and undated evidence is marked. They were not told which arm is new.
- Generator, judges, auditors and verifier are Claude models; Claude agents stand in for Codex, whose own web search may reach other pages.
- No estimate is scored against what happened later.

## Notes on the run

- Two of the six collections stopped while waiting for a permission and were launched again, one of them twice. They had given no answer. After that the agents were told to open only addresses that their own searches had returned. Four collections ran without this rule; all second searches in both arms had it.
- For M01 one searcher in `undated` still tried to open the third-quarter report from a link on the company's page. The permission check refused it, the searcher did not try again, and its figures are not in the brief.
- One searcher in `current` (M01, M02) opened one page over its budget and did not use it. One in `undated` (M05) made three searches instead of two for a question that stayed unanswered.
- One writer in `current` also read the format checker and the settings of its own task. One auditor saw the file names in the work folder before reading the rule against it.
- One auditor did not start and was launched again. It had given no answer.

To rerun, check out `185fd96`, with `main` at `c37808c` in a second worktree.
