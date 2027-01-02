# Results: with the latest report the briefs were preferred eight times to two

2026-12-23. Protocol frozen at `64eee51`, briefs committed at `6482622` before judging. The numbers in the table come from `summary.json`, which `run.py summarize` works out again from this folder.

**All three conditions of the decision rule hold, so the change is recommended for merging.** The first one holds with nothing to spare: four more briefs were asked for, and there are four more. The judges preferred the new version in eight events and the old one in two, with two undecided. Luck alone would give a split that uneven, one way or the other, about once in nine times.

| | current | figures |
|---|---|---|
| **Preferred by the judges (2 undecided)** | **2** | **8** |
| Briefs with an actual margin for the third quarter or the nine months | 8 | 12 |
| Briefs that set the effect against actual profit or earnings per share | 2 | 6 |
| **Briefs with both (primary outcome)** | **2** | **6** |
| Briefs that turn the event into profit with actual margins or costs | 1 | 1 |
| Paragraphs from the reports / briefs that cite one | 0 / 0 | 13 / 12 |
| Estimates / of those with an input from the reports | 60 / 0 | 60 / 11 |
| Passages read / with a confirmed material error / minor only | 120 / 2 / 3 | 120 / 0 / 1 |
| Questions answered in full / in part / not at all | 7 / 32 / 32 | 3 / 37 / 31 |
| Characters of a brief | 9,613 | 9,687 |
| Model calls of the product | 155 | 154 |

The two readers of the primary outcome agreed on 68 of 72 answers. If one reader is enough, the count is 3 against 7, the same distance. The primary outcome is not a clean sweep: six events pass only in the new version (W01, W02, W04, W05, W06, W12) and two only in the old one (W07, W08). Luck alone would give a split like that about three times in ten.

## How much of it comes from the reports

Less than eight to two suggests.

- **The old version's search had already found the latest margins in eight of the twelve events.** Among these the new version was preferred in four and the old one in two, with two undecided. In the other four (W02, W04, W10, W12) the new version was preferred every time.
- By the reasons that the judges give, the new paragraph decided three events: W04, W10 and W12. In W05 it is part of the reason. The other four wins (W01, W02, W06, W07) and both losses (W08, W11) were decided by what the second search happened to find. This is a reading of the reasons by someone who knew the versions.

## What changed for the reader

- **W04 敬鵬 raises the capital of its Thai subsidiary.** The new brief takes the half-year figures from the nine months and gets 598 million NT dollars of operating income for the third quarter, 61% of the nine months. It then asks whether that profit can carry the depreciation of the new plant. The old one asked for the third quarter too, did not find it, and stayed with the gross margin of 12.1% of the first half.
- **W10 擎邦 wins engineering work for 1.1157 billion.** The new brief starts from a gross margin of 13.2%, operating costs of 3.2% and a tax rate of 19.5%. The old one says itself that it has no margin of the company, and assumes 10%.
- **W12 寶島科 buys 寶聯光學.** The new brief shows that revenue of the nine months rose by 336 million while operating income did not move, because costs took the whole gain. The old one had no report after the first quarter.

## What looks worse

- **W09 合晶: the nine months hid the turn in the third quarter.** The old version had no margin at first, asked for the quarter, and found 22.84%. The new one already had the nine months, asked for nothing shorter, and gives no profit for the quarter. One judge preferred the old brief for that, the other called it a draw. The tables have no single quarter, and the paragraph says so, but that did not make the planner ask.
- The event is still rarely turned into profit with the company's own margins: one brief in each version. The writers put the margin of the project in as an assumption, which does not count.
- Fewer questions were answered in full, three against seven. By a count of keywords 17 of the old version's 71 questions ask about results of the third quarter or the nine months, and 12 of the new one's. The ones asked instead are harder to answer.

## Errors

No reader found the nine months called a quarter. Of the 32 sampled passages that cite the new paragraph one has an error, a minor one: a reference is missing. Both material errors are in the old version (W05, W06), and neither is about something that the tables would have settled.

## Deviations

[DEVIATIONS.md](DEVIATIONS.md) was written as they happened.

- **W03 大統益, both versions.** The page reader refused a list on the company's site, and both searchers opened it under another host name, which their task forbids. One of them also put addresses together itself and made one search too many. Both reported it. Their answers were kept, because taking the pages out would have favoured the new version. Without W03 the preference is 8 to 2 with one undecided, the primary outcome 6 to 2, and the errors are the same.
- The searchers of W07 to W12 were started with one more sentence that repeats this rule, in both versions.
- One reader of passages answered 16 seconds after the limit of 15 minutes and was kept.
- No agent hung and none was started twice. The environment refused to start one copying agent in the background, and it was started in the foreground.
- The searchers do not report how many calls they made, so whether all of them kept to their budget is not known.

## Not checked

- **The download itself.** This environment blocks `mopsfin.twse.com.tw` for programs, so agents copied the rows through a page reader and the program read them in the form of the official file. `python -m research_app.tw_open_data 2330` shows on another computer whether the download works.
- **The full statement of over-the-counter companies.** The page reader got an error page for it, and so did the program in this test. The five companies concerned went through the two short tables. Whether a program gets the file is not known.
- Emerging companies. None was chosen, because most are missing from the current table.
- No run with Codex.
- The primary outcome is close to what the new paragraph gives.
- Nothing is scored against what happens later.

## Cost

132 agent calls: 8 for choosing events, 6 for collecting, 6 for revenue and shares, 2 for the reports, 24 drafts, 12 for the questions, 24 for second searches, 23 rewrites, 8 for judging, 8 for the primary outcome, 8 for the passages, 3 for verifying. One brief (W10, new version) was not rewritten, because its second searches found nothing new.
