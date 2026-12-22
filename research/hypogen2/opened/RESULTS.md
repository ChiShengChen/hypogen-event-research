# Results: the log became honest, the briefs did not get better

2026-12-22. Protocol frozen at `257b778`, briefs committed at `48717e2` before judging. All numbers come from `summary.json`, which `run.py summarize` works out again from this folder.

**All five conditions of the decision rule hold, the third one exactly at its limit. I do not recommend merging this version.** The judges preferred the old briefs in six events and the new ones in three, and part of that has a cause that can be fixed. The corrected version is tested on new events in `../opened_again`.

| | current | opened |
|---|---|---|
| Questions | 72 | 72 |
| Shown as answered | 54 | 24 |
| **Of those, without anything the question asks for** | **35** | **8** |
| Shown as not found, although both readers find something | 0 | 1 |
| Share of the asked items delivered | 14.5% | 14.7% |
| Preferred by the judges (3 undecided) | 6 | 3 |
| Passages read / with a confirmed material error / minor only | 111 / 0 / 4 | 90 / 0 / 2 |
| Pages opened again / with a wrong figure | 19 / 0 | 14 / 0 |
| Documents given to the writer | 91 | 69 |
| Figures in those documents | 332 | 220 |
| Places shown as "exists, not read" | none | 18 |
| Model calls of the product | 119 | 116 |

Difference in the share delivered: +0.2 points, 95% interval −5.5 to +5.2, resampled by event. The two readers agreed in 141 of 144 cases on whether a search had brought anything the question asks for.

## What works

- Two thirds of what the old log called found had nothing in it that the question asked for. With the new version it is one third, and those eight are borderline answers, such as a product mix where customers were asked for. None is a download list.
- Asking for an answer did not make the searcher invent one. On the 33 pages opened again, 349 figures and facts were confirmed, 2 could not be checked and none was wrong.

## What does not

**The new version brings the writer a third fewer figures.** Without the two events whose searches failed it is 220 against 317. A gap of that size between two equal versions would come up about once in seven times with ten events, so the cases below say more than the total. The instruction calls a related page worth nothing when it does not settle the question, and the searcher then often leaves it out:

- R02 競國: both versions read the same exchange page. The old one reported the pre-tax profit of three quarters from it, and both judges chose the old brief for the calculation built on that. The new one listed no source for that question.
- R08 Hyundai Rotem: the old one brought last year's revenue and operating profit from the company's summary page. They answered no question, but they let the writer say how small the order is. The new one brought nothing.

The other four losses have other causes. In R05 the new version's search failed for a reason of the test setup (below). In R04 it did not find the page that the old one used. In R06 and R11 the judges chose between calculations and not between sources.

## Searches that gave no answer

Six of the 24 search files hung and were started once more, as the protocol says. Three answered then (R03 and R04 in the new version, R04 in the old). Three hung again and count as failed: R09 Gabler in both versions, which leaves two identical briefs, and R05 FAN Communications in the new version only (`hung.json`). At least two of the hangs were waits for a permission to open a page. The product has no such step.

One agent reported that it went over the budget of page opens on two of six questions (R10, old version).

## Not checked

- No run with Codex, and nothing here is scored against what happens later.
- The program's check for pages that only returned an error is covered by unit tests alone.
- 201 passages with six minor errors is a low rate. The earlier test that read single passages looked only at passages that had been changed because something seemed wrong with them, so the two cannot be compared.

## Cost

117 agent calls, six restarts included: 3 for the events, 6 for collecting, 12 drafts, 6 for the questions, 30 for searches, 19 rewrites, 8 for judging, 12 for reading the questions, 8 for the passages, 10 for opening pages again, 3 for verifying. Before that, 19 calls went into the rehearsal.
