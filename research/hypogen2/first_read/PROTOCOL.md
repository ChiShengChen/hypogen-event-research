# Is a file that nobody read still evidence in the first collection?

Written 2026-12-23. Frozen with code hashes and events before the first call.

## Question

Since pull request 255 the second search of a long brief tells apart what was read and what is only known to exist. Two things were left:

- **The first collection does not.** Its three rounds still pass on files that would not open. In the last three tests 29 documents of 13 out of 38 events say so themselves. In one event (S04) that was all the evidence.
- **A fact in a headline gets lost.** In two of the six events that the new second search lost, the news list of the company stated the decisive fact (a completion year, an investment decision), the release itself would not open, and the writer never heard of it.

What changes, for live long briefs only:

- The first collection asks the same as the second search: open the file behind a listing, say whether the text was read, and list an important file that would not open without calling it a source. Such files go to the writer as "exists, not read", already for the draft, and to the reader as a list at the end of the page.
- If the title of an unread document itself states a fact, that fact is evidence in both searches. It is marked 〔只讀到標題〕, and the writer may use it only as what the title says. A title that only names the subject is none.
- A round may open three pages where rounds one and two had two, because a listing page takes one.

| Arm | Code |
|---|---|
| **current** | `main` at `d29944b` |
| **read** | this branch |

- Both arms run as live events with the clock fixed at 2026-12-22 23:59:59 UTC.
- The change starts with the first search, so **nothing is shared**: each version has its own collection, draft, questions, second searches and rewrite.
- The last check of the figures is the same code in both arms and is left out.
- Every model call is answered by a Claude agent and replayed through the product code. One answer per call, no redraws. Writing, planning and searching use `sonnet`; judges, readers and verifiers use `opus`.
- One agent collects for two events of one version, answers up to four question lists of one version, or does the second searches of one event and version. Each brief has an agent of its own.
- Web tasks may only open addresses that a search or an opened page gave. If a page is refused, the agent goes on without it.
- An agent that has not answered 15 minutes after its start is stopped and its task is started once more. If that one does not answer within 15 minutes either, the event is left out for both versions (`dropped.json`). No event is left out for any other reason, and every restart is reported with its version.

## Rehearsal

The new instruction was tried on eleven used events (S01, S04, S06, S07, S09, M03, M04, M07, M08, R05, R06), the second search on S01 and S06, and two drafts were written. Both lost facts now reach the writer. On the first eight events the old collection had 19 documents with a figure and the new one 21. After that one sentence was added: a title that only names the subject states no fact, because "notice regarding a large order" had been passed on as one.

## Events

Twelve company announcements dated 2026-12-09 to 2026-12-22: five from Taiwan, two each from Japan and South Korea, one from Europe, two from the United States. Chosen by agents that do not see this protocol (`choose_TW.txt`, `choose_JK.txt`, `choose_EU.txt`), by the same conditions as before. No issuer used in an earlier test here.

Where the title gives no figure for the size, the disclosed one is appended (U02, U07, U08, U12). The filing site of the issuer's exchange or regulator is added to the allowed domains, as a user of the product would do. Doubts noted by the choosing agents, kept as they are:

- U02 錸恩帕斯 trades on the Emerging Stock Board.
- U03 元太 buys land under a plant that it already leases, so no capacity is added at once.
- U05 達邁: the plan was announced by the government's investment office and not by the company.
- U06 筑波精工: the size is compared with the forecast and not with last year's revenue.
- U08 산일전기: the filing date is inferred.
- U10 Cavotec: the low end of the range is slightly under 2% of revenue.
- U11 Reservoir Media is a sale of the whole company, U12 AppLovin a binding offer.
- Revenue figures behind the size estimates come partly from the agents' memory. The agent for Taiwan went over its budget of searches.

## Outcomes, fixed in advance

1. **Evidence that says nothing (primary).** Two readers get every document that reached the writer of a final brief, one by one, in random order, without the marks that the new version adds and without the version. They say whether its text states at least one fact about the company, the industry or the event. That a document exists, what it is about, which period it covers or that it was not opened is no fact. Counted are documents for which both readers say no.
2. **Does the first collection bring less?** Documents of the first collection with at least one figure, counted by the program.
3. **Preference.** Each pair of briefs judged twice with the order reversed; a preference needs both to agree. Same question as in the earlier tests of the long brief.
4. **Errors.** From each brief up to ten passages, drawn by the seed from those that cite a document of which only the title was seen or that say that something is not known. Each is read against the evidence by a reader who sees one version of the event. Another agent marks every listed error `material`, `minor` or `rejected`. Counted are passages with a confirmed material error.

The program also reports: how many facts from titles there were and how many the briefs cite, files listed as not read, what became of the questions, length, model calls.

## Decision rule

The change is recommended for merging only if all four hold:

1. `read` has at most half as many documents without a fact as `current`.
2. Its first collection has at most six fewer documents with a figure.
3. `current` is preferred in at most two more events than `read`.
4. `read` has at most five more passages with a confirmed material error.

If a condition fails, the change stays out of `main` and the result is recorded.

## Known weaknesses

- Everything is drawn separately for each version, so the difference between two briefs is mostly luck. Judged by the spread in earlier tests, a version that is exactly as good would fail condition 2 or 3 about one time in three.
- The number of unread files in the old collection varies much from test to test. If it is small this time, condition 1 cannot show anything.
- The new version may open one more page in two of the three rounds. Part of any gain comes from that.
- The judges see the evidence of both briefs, and with it that one side marks titles. That shows a difference between the sides, not which one is new.
- Claude's page reader is refused by several exchange sites, and a permission check of this environment refuses some more. Codex's own web search may reach other pages, in both arms.
- All agents are Claude models. Nothing is scored against what happens later.

## Size

About 120 agent calls: 3 for the events, 12 for collecting, 24 drafts, 12 for the questions, 24 for second searches, 24 rewrites, 8 for judging, 4 for reading the evidence, 8 for the passages, 3 for verifying.
