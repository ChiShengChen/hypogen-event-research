# Results: an honest log, and briefs as good as before

2026-12-23. Protocol frozen at `6f83315`, briefs committed at `605b113` before judging. All numbers come from `summary.json`, which `run.py summarize` works out again from this folder.

**All five conditions of the decision rule hold, so the change is recommended for merging.** It makes the record of the second search honest. It does not make the briefs better: the judges chose each version six times.

| | current | opened |
|---|---|---|
| Questions | 84 | 84 |
| Shown as answered | 61 | 36 |
| **Of those, without anything the question asks for** | **25** | **5** |
| Shown as not found, although both readers find something | 0 | 1 |
| Share of the asked items delivered | 17.1% | 17.9% |
| Questions for which the writer got at least one figure | 52 | 48 |
| Figures in the documents given to the writer | 401 | 470 |
| Preferred by the judges (2 undecided) | 6 | 6 |
| Passages read / with a confirmed material error / minor only | 138 / 0 / 9 | 133 / 0 / 4 |
| Documents given to the writer | 98 | 129 |
| Places shown as "exists, not read" | none | 62 (38 different files) |
| Characters of a brief | 10,103 | 9,802 |
| Model calls of the product | 139 | 138 |

Difference in the share delivered: +0.8 points, 95% interval −3.5 to +6.0, resampled by event; better in 7 questions, worse in 8. The two readers agreed in 165 of 168 cases on whether a search had brought anything the question asks for.

By market, opened to current: Taiwan 2–2, Japan 1–1, South Korea 1–1, Europe 0–1, United States 2–1.

## What changed for the reader

- Of what the old log called found, 41% had nothing that the question asked for. Now it is 14%. These five give a neighbouring fact, such as spending for half a year when nine months were asked for (S02), or a preferred share balance from 2023 (S07).
- "Not disclosed" is written less often where the document was simply not read. The words 未揭露, 沒有揭露, 未公布 or 未公開 stand 55 times in the old briefs and 23 times in the new ones; 沒有讀到 and similar wording 3 times and 76 times. Of the 13 confirmed minor errors nine are this mistake, seven of them in the old briefs.

## Why events were lost

- **S01 信紘科 and S06 JX金属: a fact in a headline.** The news list of the company's own site said that the building is due in 2029, and that a further investment in crystal materials had been decided on the day of the event. The old version passed the list on as evidence. The new searcher saw the same lines and noted them among its gaps, but the release itself would not open, so the writer never heard of them. In both events both judges named this as the reason. This is a cost of the new rule and not luck.
- S13 Trane: the old version opened the investor presentation. The new one knew that it exists, did not open it, and did not list it as unread, although the instruction asks for that.
- S08 NC: the same financial page opened at its mobile address for the old version and failed at its desktop address for the new one.
- S03 仲琦: the monthly revenue page opened for the old version and not for the new one.
- S11 Norske Skog: the judges chose between two calculations.

The six wins (S02, S05, S07, S09, S12, S14) also rest on what only one side had read or worked out, such as a fall in cash (S12) or the size of a claim against the company (S14).

In S04 大立光 both second searches brought nothing, so the two briefs are the same draft. All four documents of its first collection are titles of files that nobody opened.

## Deviations

- No agent hung and none was started again, so no event was left out.
- A permission check of this environment refused some pages, in six events for the old version and in seven for the new one. The product has no such check. In S05 it was the same four files for both.
- One searcher of the old version ran 14 queries where 12 were allowed (S09). One reader listed the names of the files in the work folder before it had read the rule against that. One of the agents that chose the events opened an exchange page, which came back empty.

## Not checked

- No run with Codex, and nothing here is scored against what happens later.
- The program's check for pages that only returned an error is covered by unit tests alone.
- This was the second test of the change. The first version met its conditions with one of them at the limit and was not recommended (`../opened/RESULTS.md`).

## Cost

116 agent calls: 3 for the events, 7 for collecting, 14 drafts, 8 for the questions, 28 for searches, 25 rewrites, 8 for judging, 12 for reading the questions, 8 for the passages, 3 for verifying. Before that, 4 for the rehearsal.
