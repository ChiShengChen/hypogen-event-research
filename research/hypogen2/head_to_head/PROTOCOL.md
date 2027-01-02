# Is the long brief better than asking the same model directly?

Written 2026-12-23. Frozen with code hashes and events before the first call.

## Question

Since the long brief exists, every test has compared one version of it with another. The last comparison with a direct request was on the short cards, and the cards lost: 0 to 9 on Claude, with 2 undecided (`claude_three_arm/RESULTS.md`). This test asks whether the whole pipeline, as it stands on `main`, is worth having: does it write a better brief than the same model that gets one good prompt, the web and at least the same search budget?

| Arm | What it is |
|---|---|
| **hypogen** | `POST /events/deep` on `main` at `0414fa8`: three collection rounds, official Taiwanese figures, a draft, six questions and the fixed one, a rewrite, the last check of the figures |
| **direct** | One agent with one prompt (`direct.txt`): the announcement, what the reader wants to know, a few rules on sources, and the web |

## What is equal

- **Model.** `sonnet` writes, searches and checks in both arms.
- **Search budget.** The pipeline may use up to 21 searches and 30 page opens for a Taiwanese event, 19 and 27 for others, and its program reads up to four official tables. The direct agent may use 22 searches and 34 page opens, in any order.
- **What is asked for.** `direct.txt` names the same contents as the pipeline's sections: the path to profit, the size, the supply chain, a thesis and at least two scenarios, rival explanations, what to check next, what is missing. It has the same bans (no invented quotes, consensus, prices or probabilities) and no limit on length. It says that about ten thousand characters are normal, which is what the pipeline writes.
- **Input.** The same title, company, date and address. Both work on the same day.
- **Rules for the web.** Only addresses that the task file, a search or an opened page gave. A refused page may not be opened another way.

## What is not equal

- **The direct agent has one context.** It sees everything it has read when it writes, and it plans its own work. The pipeline passes summaries from call to call. That is the difference under test.
- **The pipeline uses more tokens**, about seven calls of an agent for each event against one. Tokens and calls are recorded for both.
- **The pipeline only opens official domains** and news wires. The direct agent may read any site.
- **Against hypogen:** the step that reads revenue by product from SEC filings is left out, because this environment cannot hand the program the files. This touches the two American events.
- **For direct:** the prompt is better than what most people would type, and a format check tells the agent when a citation has no source.
- The official Taiwanese rows are copied by agents through the page reader and handed to the program in the form of the files, as in the last tests. The full statement of over-the-counter companies is refused, as the page reader gets it.

## Events

Twelve announcements dated 2026-11-02 to 2026-12-21: three of companies listed on the Taiwan Stock Exchange, three over the counter, one each from Japan and Korea, two from Europe, two from the United States. Six agents that do not see this protocol filled three slots each (`choose_*.txt`). The first that keep the conditions are used, in the order of the slots. Three were passed over: 中鼎, a newspaper's sum of contracts for the year, 力成, at about 1.5% of revenue, and 智崴, which gives no amount. No issuer used in an earlier test here.

Where the title gives no figure for the size, the disclosed one is appended. The exchanges' sites are added to the allowed domains of the Taiwanese events, and the company's own site is the one in the official company profile. Titles, dates and amounts were read again on the page by two other agents, except Y04 and Y06, whose page refused the second reader. Doubts, kept as they are:

- Y01 強盛新: the title is a newspaper's and mentions the share price. The filing is a day older than the report.
- Y03 台亞 sells land of a subsidiary and names no buyer yet. Y05 崑鼎 buys from its parent company.
- Y07 NGK includes about a third that was announced earlier. Y12 NeoVolta gives a quantity and no value.
- Y09 artec and Y10 Serstech are very small companies.

## Procedure

- Live events with the clock fixed at 2026-12-22 23:59:59 UTC. Every model call of the pipeline is answered by an agent and replayed through the product code. One answer per call, no redraws, one direct brief per event.
- `opus` judges, reads, verifies and opens pages again. The readers see text and evidence, not which arm wrote it. The two arms look different, so a judge can tell that two methods are at work, but not which is which. The program's own notes are removed from the pipeline's text.
- **A page that waits for a permission counts as refused.** An agent that hangs on one is stopped after 15 minutes, 30 for the direct ones, and goes on from where it was without that page. An agent that hangs for another reason is started once more. If that fails too, the event is left out for both arms (`dropped.json`). Departures from this protocol are written into `DEVIATIONS.md` when they happen.

## Outcomes, fixed in advance

1. **Preference (primary).** Each pair judged twice with the order reversed; a preference needs both to agree. The question is the one of all earlier tests: which brief helps a professional investor more to see how the event reaches profit, how large it is, and what to check next. Length, labels and the number of figures earn nothing by themselves.
2. **Errors.** From each brief up to ten passages with a figure on revenue, profit or cash, drawn by the seed, read against the brief's own evidence and the official rows. Another agent marks every listed error `material`, `minor` or `rejected`. Counted are passages with a confirmed material error.
3. **Are the sources reported correctly?** Two cited sources of each brief are opened again and their figures compared.
4. **Where does the difference lie?** Two readers answer four questions on each brief: is the effect on profit worked out with the company's own figures; does it name a supplier, customer or rival that the announcement does not, with a source and an effect; does it give a threshold with a place and a time that would change the view; does it face a published fact that speaks against its thesis.

Also reported: Taiwan and abroad apart, how often the longer brief wins, tokens and calls.

## Decision rule

- **The pipeline is better** if it is preferred in at least five more events, with at most two more passages with a confirmed material error and at most two more sources with a wrong figure. Then the quality is good enough for the purpose, and work moves on to saving, showing and settling the briefs.
- **Asking directly is better** if it is preferred in at least five more events. Then the reasons and the four questions say what to repair, or whether to use the prompt instead.
- **Otherwise there is no clear difference**, and the pipeline has to justify its extra calls by its errors, its sources or the four questions.

With nine to twelve decided events, two equally good arms would give one of the first two results by luck in 11 to 23% of such tests, half of that for each. If the pipeline really were preferred three times out of four, the test would say so in 53 to 71%. So a true advantage can be missed, and "no clear difference" does not mean that both are equally good.

## Known weaknesses

- Twelve events, one brief per arm and event. Part of any result is the luck of a search.
- The judges are Claude models and measure usefulness, not truth. Nothing is scored against what happens later.
- Claude stands in for the model that the product would use. A model with another search tool may do better or worse in either arm.
- The author of this test also wrote the pipeline. The prompt of the direct arm is frozen with the code, so that a reader can judge whether it is a fair one.

## Size

About 125 agent calls: 8 for the events, 6 for collecting, up to 7 for official rows, 12 drafts, 6 for the questions, 12 for second searches, 12 rewrites, 12 last checks, 12 direct briefs, 8 for judging, 8 for the four questions, 8 for the passages, 3 for verifying, 8 for opening sources again. The rehearsal took one, the direct prompt on an event of the last test.
