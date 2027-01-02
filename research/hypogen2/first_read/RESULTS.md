# Results: empty evidence is gone, and the briefs did not suffer

2026-12-23. Protocol frozen at `aba8537`, briefs committed at `cb487b9` before judging. The numbers in the table come from `summary.json`, which `run.py summarize` works out again from this folder.

**All four conditions of the decision rule hold, so the change is recommended for merging.** Documents without a single fact fell from nine to none. That the briefs got better is not shown: six events to four is within luck.

| | current | read |
|---|---|---|
| Documents given to the writer | 151 | 158 |
| **Of those, without any fact** | **9** | **0** |
| Documents of the first collection | 45 | 59 |
| Of those, with at least one figure | 28 | 35 |
| Figures in them | 130 | 135 |
| Facts that stand only in a title / cited in the brief | not marked | 8 / 6 |
| Files shown as "exists, not read" | 31 | 39 |
| Questions answered in full / in part / not at all | 7 / 29 / 36 | 1 / 36 / 35 |
| Preferred by the judges (2 undecided) | 4 | 6 |
| Passages read / with a confirmed material error / minor only | 81 / 0 / 6 | 85 / 0 / 1 |
| Characters of a brief | 9,829 | 9,404 |
| Model calls of the product | 155 | 155 |

The two readers agreed on 307 of 309 documents. The other two are titles in U08 that state a signed supply contract and its date but no amount.

By market, read to current: Taiwan 3–1, Japan 0–1, South Korea 1–1, Europe 1–0, United States 1–1.

## What changed for the reader

- **No empty document reaches the writer.** The nine of the old version stand in six events. Seven came from its first collection, for example a page that only links to three quarterly reports (U05) and a list of filings without their content (U08).
- **A title counts for what it says and no more.** Eight facts came from titles, in five events. The briefs cite six of them and name the title as the source. Ten of the checked passages lean on such a title, covering five of the six, and none has an error.
- **U08 산일전기 shows the difference.** The filings would not open for either version. The old writer had two lists and a page with an attachment, and called terms "not disclosed" three times. The new one had three filings by title, wrote that their content was not read, and names nine filings by number for the reader to open. One of them is the decision of August to acquire tangible assets. The old search had met it too, but it counted as nothing found, so the writer never heard of it. Both judges give it among their reasons for preferring the new brief.
- "Not disclosed" for a document that was only not read makes up five of the six minor errors of the old version and none of the new one's.

## What looks worse

Questions answered in full fell from seven to one. The same code as `current` answered 2 of 84 in full in the last test, so its seven are more likely the exception. Answered at least in part were 36 and 37 of 72.

## Why events were lost

None of the four losses comes from the change.

- U04 中信金: neither version could open the latest quarterly presentation. The old one asked for the number of shares and found both banks in a table of the exchange. The new one did not ask.
- U09 유진로봇: both asked the same question. Only the old search opened the English news page of the company, where a contract is given as a share of last year's revenue.
- U06 筑波精工: both read the same interim report. The old brief worked out the result of the whole year and used an order that had been lost and won back. The new summaries left that order out.
- U12 AppLovin: the judges chose between two calculations.

Apart from U08, the wins rest on the same kind of luck: revenue up to November (U02), capacity and output (U05), the accounts for 2024 (U10), or the calculation chosen (U03, U11).

## Deviations

- No agent hung and none was started twice, so no event was left out. The launch of one judge was refused by the environment and repeated.
- By the notes of the searchers, sites refused the page reader under their robots rules in eight events for the old version and in seven for the new one.
- One searcher of the old version ran 13 queries where 12 were allowed (U04).
- The agent that chose the Taiwanese events went well over its budget of searches, and tried one address that it had put together itself. That call failed.
- U05 達邁 misses one of the conditions for events: the government's investment office announced the plan, not the company. This was known before the freeze.

## Not checked

- No run with Codex. Its own web search may open other pages, and its models may set the marks differently.
- Nothing is scored against what happens later.
- The new version may open one more page in two of the three rounds. Part of the extra documents comes from that.
- The primary outcome is close to what the new instruction asks for. It shows that the writer gets no empty files, not that the briefs are right more often.
- Eight facts from titles are few. Whether a title ever says more than its document cannot be told here, since none of these documents was opened.

## Cost

119 agent calls: 3 for the events, 12 for collecting, 23 drafts, 12 for the questions, 24 for searches, 22 rewrites, 8 for judging, 4 for reading the evidence, 8 for the passages, 3 for verifying. Before that, 10 for the rehearsal.
