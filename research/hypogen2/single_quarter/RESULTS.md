# Results: four more briefs rest on the latest quarter, and the judges see no clear difference

2026-12-23. Protocol frozen at `c228523`, briefs committed at `ead1297` before judging. The numbers in the table come from `summary.json`, which `run.py summarize` works out again from this folder.

**All four conditions of the decision rule hold, so the change is recommended for merging.** The first one holds with nothing to spare: eleven old briefs did not pass, a third of them is four, and there are four. The judges preferred the new version in five events and the old one in three. Two are undecided and two pairs are the same brief. Luck alone gives a split at least that uneven about three times in four, so the preference shows nothing either way.

| | current | figures |
|---|---|---|
| **Briefs that compare the third quarter alone and use it (primary outcome)** | **1** | **5** |
| Briefs that state an actual margin or profit for the third quarter alone | 3 | 5 |
| Briefs that compare it with another quarter or the first half | 2 | 5 |
| Briefs whose thesis, size, scenario or threshold uses it | 2 | 5 |
| Preferred by the judges (2 undecided, 2 the same brief) | 3 | 5 |
| Passages read / with a confirmed material error / minor only | 120 / 0 / 4 | 120 / 0 / 2 |
| Files brought by the new question / with a figure that the page contradicts | – | 11 / 0 |
| The planner's questions answered in full / in part / not at all | 0 / 26 / 46 | 0 / 26 / 46 |
| Characters of a brief | 10,325 | 10,288 |
| Model calls of the product | 156 | 167 |

The two readers of the primary outcome agreed on all 72 answers. Four events pass only in the new version (X01, X04, X08, X12) and none only in the old one. X03 passes in both.

## The question works by reading again, not by finding

**Ten of its eleven files were at hand already.** The first collection had brought them and summarized them without the quarter. The question gets a list of these files, and its searcher opened them once more. The figures behind all four gains come from such a file.

| | What it brought | From |
|---|---|---|
| X01 昇陽半導體, X04 上品 | profit before tax and earnings per share of the quarter, by subtraction | the exchange's one-page sheet of the company |
| X08 陽明 | revenue, gross margin and net margin quarter by quarter | the presentation of December |
| X12 立盈 | the half-year and the second quarter, which give the third by subtraction | the half-year report |
| X02 均豪, X03 旺矽 | revenue of the quarter only | the page with monthly revenue |
| X05 遠雄來, X07 沛亨 | the same quarter a year ago, for X07 also the first quarter | last year's report, a presentation |
| X06 潤德, X09 美琪瑪, X10 大眾控 | nothing | the files could not be opened |

X11 美喆-KY was not asked about, because the program found no official figures for it.

## How much of the preference comes from it

- **Eight events with a file from the question:** the new version won four (X01, X02, X07, X12) and lost two (X03, X04), with two undecided (X05, X08). By the judges' reasons its figures are part of all four wins. Both losses were decided by other estimates in the briefs.
- **Two events where it found nothing (X06, X09):** one win each. Their rewriting calls differ in a single line, the name of a file that could not be read, and both judges still agreed on a winner both times. A win of this size needs no cause.
- This is a reading of the reasons by someone who knew the versions.

## What changed for the reader

- **X01 昇陽半導體 buys machinery from KLA.** Revenue of the third quarter rose by 7.4% on the quarter before, profit before tax by 2.6%. The new brief asks whether depreciation is already eating the growth. The old one has no profit for any quarter of 2026.
- **X12 立盈 buys land and a plant.** The new brief gets a gross margin of about 54.3% for the third quarter against 56.0% for the second, with revenue down 4.8% and costs down about 1%. The old one had a rougher figure and said that it could not tell whether the margin fell.
- **X08 陽明 orders six ships.** The new brief shows a gross margin of 7%, 18% and 37% in the three quarters, and that most of the added revenue became gross profit. The old one had the 37% and worked out about 13.0% for the first half, but did not set one against the other.
- **X04 上品 buys a plant.** The new brief shows a pre-tax margin that rises from 22.2% to 24.4% and 26.0%. Both judges preferred the old brief all the same, for its estimate of what the plant adds.

## What looks worse

- **It finds the quarter less often than in the rehearsal**: 4 of 11 companies here, 9 of 12 there. Of the 17 files that it named without having read them, 11 could not be opened. Among these are the third-quarter reports or notices of five companies (X02, X03, X06, X10, X12). At least some waited for a permission that nobody gave, so a page reader without such a check may do better. That was not tested.
- None of its eleven questions was answered in full. The operating income of the quarter was found directly for no company.
- **A quarter invites a new mistake.** The brief of X01 calls a year's depreciation about 80% of one quarter's profit before tax. One judge calls this slightly misleading. No reader of passages listed it.

## Without X01

The searcher of X01 opened four pages where three are allowed, and that favours the new version. Without X01 the primary outcome is 1 against 4, ten old briefs do not pass and three gain, so **the first condition would fail by one event**. The preference would be 4 to 3. The profit before tax that the gain rests on comes from one of the first three pages; the fourth gave the revenue of the second quarter. The protocol leaves no event out for this, so the rule is read with X01.

## Deviations

[DEVIATIONS.md](DEVIATIONS.md) was written as they happened.

- **Six events would have been left out by the letter of the protocol.** Three collecting agents hung twice, each on a page that waited for a permission that nobody gave. They went on with that page counted as refused. The collection is shared by both versions.
- Two official tables came first in an old state, and both copying tasks were done again before any draft existed.
- One search too many in the planner's questions of X04, shared by both versions.
- The last four checks of passages were interrupted by the weekly limit of the account and went on where they had stopped. One of these agents listed the names in the work folder, against its rules.

## Not checked

- **The download itself**, as in the last test: agents copied the official rows through a page reader. `python -m research_app.tw_open_data 2330` shows on another computer whether it works.
- **No run with Codex**, whose own web search may open other pages.
- Quarters other than the third. The question for a first-quarter report is covered by unit tests only.
- The primary outcome is close to what the change does. It shows that the quarter is used, not that the brief is right more often.
- Nothing is scored against what happens later.

## Cost

110 agent calls: 8 for choosing events, 9 for collecting (3 of them stopped), 7 for copying rows (2 done again), 12 drafts, 6 for the questions, 16 for second searches, 22 rewrites, 8 for judging, 8 for the primary outcome, 8 for the passages, 3 for opening pages again, 3 for verifying. The rehearsal took 17 more.
