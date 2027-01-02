# Do the official monthly revenue and share count help a long brief?

Written 2026-12-23. Frozen with code hashes and events before the first call.

## Question

In two of the five Taiwanese events of the last test (`first_read/RESULTS.md`) the outcome turned on figures that an analyst looks up in a minute: revenue up to November (錸恩帕斯) and the number of shares (中信金). Which version had them was luck of the search. Taiwan publishes both as open data tables.

What changes, for live long briefs only:

- In its three rounds the first collection also names up to four Taiwanese companies whose revenue or costs the event would change, each with its stock code.
- The program looks them up in the official tables of the listed, over-the-counter and emerging markets. A company counts only if code and name agree. The writer gets one paragraph for each: the latest month against the month and the year before, the year to date, the company's own note, the number of shares, and what 1, 10 or 100 億元 of profit means per share.
- No model call is added.

| Arm | Code |
|---|---|
| **current** | `main` at `aa0849e` |
| **figures** | this branch |

- Both arms run as live events with the clock fixed at 2026-12-22 23:59:59 UTC.
- **The first collection is shared**, so its luck stays out of the comparison. It is made with the new instructions; `current` gets it without the list of companies. Draft, questions, second searches and rewrite are separate. Where the tables give nothing, both versions make the same call and get the same brief.
- The shell of this environment cannot reach the site of the tables. An agent copies the rows of the named companies through the page reader, and the program hands them to the product code in the form of the official file. The format check works out the three percentages of every revenue row again, and the capital from shares and par value, so a miscopied figure shows. A code that is in no table is asked for once more.
- The SEC step cannot run here, and the last check of the figures is the same code in both arms. Both are left out.
- Every model call is answered by a Claude agent and replayed through the product code. One answer per call, no redraws. Writing, planning, searching and copying use `sonnet`; judges, readers and verifiers use `opus`.
- One agent collects for two events, answers up to four question lists of one version, or does the second searches of one event and version. Each brief has an agent of its own.
- Web tasks may only open addresses that a search or an opened page gave. If a page is refused, the agent goes on without it.
- An agent that has not answered 15 minutes after its start is stopped and its task is started once more. If that one does not answer within 15 minutes either, the event is left out for both versions (`dropped.json`). No event is left out for any other reason, and every restart is reported with its version.

## Rehearsal

On the twelve events of the last test the new collection named the right companies in all five Taiwanese events, two of them with the counterparty, and none in the other seven. It brought 45 documents that were read, against 54 in the last test; 32 of them had a figure, against 34, with 146 figures against 134. Three drafts were written with the new paragraphs (U01, U03, U04). They cite them for the size of the event and for effects per share, and one found in the company's own note that its growth had nothing to do with the event.

## Events

Twelve company announcements dated 2026-12-08 to 2026-12-22: four of companies listed on the Taiwan Stock Exchange, three over the counter, three on the Emerging Stock Board, and two of foreign companies that name a Taiwanese one (文曄, 廣宇). Chosen by agents that do not see this protocol (`choose_*.txt`), in three rounds. The first round filled five slots. Its other picks were replaced because they missed the date, the listing, the size, or were a report of something already known; the tasks of the later rounds say so. No issuer used in an earlier test here.

Where the title gives no figure for the size, the disclosed one is appended (V01 to V04, V07, V08, V12). The sites of the exchanges are added to the allowed domains, as a user of the product would do. Titles, dates and amounts of V01 to V04, V06 to V08 and V10 to V12 were read again on the page, and the listing of the ten Taiwanese companies in the official tables. Doubts, kept as they are:

- V03 長興: the amount is about 1.5% of yearly revenue, under the 2% that was asked for.
- V10 施吉生技 and V12 川崎重工業 state no amount. V12 is very likely far below 2% of revenue. They show what the figures are worth when the event itself has none.
- V02 根基: the filing is that of the client, its parent company. V04 慧洋-KY cancels a sale approved in October. V05 欣銓 adds up purchases from March to December. V07 樂意 buys property for later use.
- Two choosing agents went over their budget of searches, and one tried an address that it had made up. That call failed.

## Outcomes, fixed in advance

1. **Does the brief measure the event against the real company (primary)?** Two readers get every final brief without its version and answer three questions from the text alone: is the event compared with actual revenue, as a share or multiple; does it state actual revenue for October or November 2026 or up to one of them; is the effect given in 元 per share with the actual number of shares. Assumed figures and those marked as background do not count. Counted are briefs for which both readers say yes to the second and the third question.
2. **Preference.** Each pair of briefs judged twice with the order reversed; a preference needs both to agree. Same question as in the earlier tests of the long brief.
3. **Errors.** From each brief up to ten passages, drawn by the seed from those with a figure that speak of revenue, shares or an effect per share. Each is read against the evidence and, for both versions, against the official rows, by a reader who sees one version of the event. Another agent marks every listed error `material`, `minor` or `rejected`. Counted are passages with a confirmed material error.

The program also reports: paragraphs added and cited, estimates that use them, what became of the questions, length, model calls.

## Decision rule

The change is recommended for merging only if all three hold:

1. `figures` has at least four more briefs that pass the primary outcome.
2. `current` is preferred in at most one more event than `figures`.
3. `figures` has at most two more passages with a confirmed material error.

If a condition fails, the change stays out of `main` and the result is recorded.

## Known weaknesses

- The primary outcome is close to what the new paragraph gives. It shows that the writer uses it, not that the brief is right more often.
- What the longer instruction costs the first collection is not measured here, since both arms share it. The rehearsal gives the only numbers.
- Twelve events are few. A version that is exactly as good would fail condition 2 about one time in three.
- The tables hold only the rows that were asked for, so the rule that a name must fit one company alone is not put to the test. It has unit tests.
- The judges see the evidence of both briefs, and with it that one side has paragraphs from the open data.
- Ten of twelve events are Taiwanese. For events without a Taiwanese company nothing changes except the longer instruction.
- Claude's page reader is refused by several sites, and a permission check of this environment refuses some more. Codex's own web search may reach other pages, in both arms.
- All agents are Claude models. Nothing is scored against what happens later.

## Size

About 130 agent calls: 7 for the events, 6 for collecting, 3 to 6 for the rows, 24 drafts, 12 for the questions, 24 for second searches, 24 rewrites, 8 for judging, 8 for the primary outcome, 8 for the passages, 3 for verifying.
