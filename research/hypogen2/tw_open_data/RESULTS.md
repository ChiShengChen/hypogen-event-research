# Results: with the official figures the briefs were preferred nine times to one

2026-12-23. Protocol frozen at `7ec7f35`, briefs committed at `b7ece7f` before judging. The numbers in the table come from `summary.json`, which `run.py summarize` works out again from this folder.

**All three conditions of the decision rule hold, so the change is recommended for merging.** The judges preferred the new version in nine events and the old one in one, with two undecided. Luck alone would give a split that uneven about once in fifty times.

| | current | figures |
|---|---|---|
| **Preferred by the judges (2 undecided)** | **1** | **9** |
| Briefs with actual revenue for October or November | 2 | 12 |
| Briefs with an effect per share on the actual share count | 4 | 7 |
| **Briefs with both (primary outcome)** | **2** | **7** |
| Briefs that set the event against actual revenue | 9 | 7 |
| Paragraphs from the tables / briefs that cite one | 0 / 0 | 16 / 12 |
| Estimates / of those with an input from the tables | 60 / 0 | 59 / 12 |
| Passages read / with a confirmed material error / minor only | 109 / 2 / 6 | 120 / 2 / 1 |
| Questions answered in full / in part / not at all | 7 / 33 / 32 | 3 / 44 / 24 |
| Characters of a brief | 9,932 | 10,001 |
| Model calls of the product | 156 | 155 |

The two readers of the size questions agreed on all 72 answers. By market, new to old: Taiwan Stock Exchange 3–1, over the counter 3–0, Emerging Stock Board 3–0. The two foreign events that only name a Taiwanese company were undecided.

The searchers named the right companies in all twelve events, in four of them with a second one. All 16 codes were found in the tables of exactly one market.

## What changed for the reader

- **V08 天力離岸 sublets its plant to 台達電.** The company's note in the revenue table says that its main orders were finished in April of the year 114 (2025), and the table shows 67.82 million NT dollars of revenue in eleven months. The new brief starts from there: the rent is about 1.5 times the average monthly revenue. The old one had only pages from 2022 and 2023 and weighed the lease against up to 272 blades that might still be to come.
- **V01 欣興 plans 75.2 billion NT dollars of investment.** The old brief says itself that it had no revenue figure and could not size the event. The new one puts it at 31.7% of revenue at the rate of November.
- **V10 施吉生技** discloses no amount. Set against the report for the first half, the table leaves about 40,000 NT dollars of revenue for July to November.
- **V05 欣銓:** November revenue was up 55.9%, and the company's note says that the new plant has begun production.

## How much of it comes from the tables

In six of the nine wins both judges name figures or notes from the tables among their reasons (V01, V05, V07, V08, V09, V10). In V02 they mention the missing October and November only in passing. V02, V03 and V06 were decided by what the second search found, and so was the one loss: in V04 慧洋-KY the old version found the company's own figures for October. A fair reading is that the tables helped in half of the events or a little more, and that luck of the search went both ways in the rest.

## Errors

Two passages in each version have a confirmed material error. Of the 24 sampled passages that cite a table, one has an error, a minor one about dividends. Neither material error of the new version stands in such a passage. One of them (V04) could have been avoided with the table: the writer worked out last year's revenue from the growth rate in the company's news item (29.94%), while the table gives 32.9%.

## What looks worse

- Fewer briefs set the event itself against actual revenue, seven against nine. Two of the five that do not have no amount to compare (V10, V12). The other three are purchases of property or a plant (V06, V07, V09), where the new briefs work out the yearly cost instead.
- The number of shares was in the evidence of all twelve, but five briefs make no effect per share of it (V04, V05, V09, V11, V12).

## Deviations

- No agent hung and none was started twice, so no event was left out. The launch of one choosing agent was refused by the environment and repeated.
- The protocol says that two choosing agents went over their budget of searches. By their own notes it was four of seven.
- Two agents of the new version, a searcher (V09) and a writer (V11), printed the format checker, and the writer and one reader of the size questions listed the file names of the work folder. By their own account none opened a file of another task.
- One picture on a company's site needed a permission that nobody answered (V09, new version). The agent went on without it.

## Not checked

- **The download itself.** This environment blocks `mopsfin.twse.com.tw` for programs, so agents copied the rows through a page reader and the program read them in the form of the official file. `python -m research_app.tw_open_data 2330` shows on another computer whether the download works.
- No run with Codex. Its searches may name other companies or none.
- What the longer instruction costs the first collection. Both arms shared it.
- The rule that a name must fit one company alone. The tables held only the rows that were asked for.
- The primary outcome is close to what the new paragraph gives. The preference is the stronger evidence.
- Nothing is scored against what happens later.

## Cost

130 agent calls: 7 for the events, 6 for collecting, 6 for the rows, 24 drafts, 12 for the questions, 24 for second searches, 24 rewrites, 8 for judging, 8 for the size questions, 8 for the passages, 3 for verifying. Before that, 10 for the rehearsal.
