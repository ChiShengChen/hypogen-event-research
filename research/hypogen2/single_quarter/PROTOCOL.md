# Does the latest quarter on its own help a long brief?

Written 2026-12-23. Frozen with code hashes and events before the first call.

## Question

In the last test (`tw_income/RESULTS.md`) the nine months from the official tables hid a turn in the third quarter of 合晶: the old version asked for the quarter and found it, the new one had the nine months and did not ask. The tables have no single quarter and no year before.

What changes, for live long briefs whose company has a report in those tables:

- **One more question for the second search**, besides the up to six of the planner: the latest quarter alone, against the quarter before and the same quarter a year ago. If it cannot be found, the year to date up to the quarter before will do, because the official nine months less the half-year give the quarter.
- **For this question the searcher is told which files are already at hand.** The quarterly report is often among them, summarized without the quarter.
- Only the first company is asked about. That is one more search call for each brief. The planner is not told of the question, and the page marks it as 固定追問.

| Arm | Code |
|---|---|
| **current** | `main` at `7d5adc1`: the nine months, no fixed question |
| **figures** | this branch: the same and the fixed question |

- **The two arms differ in little.** First collection, official rows, draft, the planner's questions and their searches are the same calls in both, and the same call has one answer. Only the new search and the rewrite are separate. In earlier tests the luck of the second search decided many events; here it cannot. If the new search brings nothing, both briefs can be the same, and such a pair is not judged.
- Everything else is as in the last test: live events with the clock fixed at 2026-12-22 23:59:59 UTC, rows of the official tables copied by agents through the page reader and handed over in the form of the files, the full statement of over-the-counter companies refused as the page reader gets it, SEC step and last check left out.
- Every model call is answered by a Claude agent and replayed through the product code. One answer per call, no redraws. Writing, planning, searching and copying use `sonnet`; judges, readers, verifiers and those who open pages again use `opus`.
- Web tasks may only open addresses that the task file, a search or an opened page gave. A refused page may not be opened another way, also not under another host name.
- An agent that has not answered 15 minutes after its start is stopped and its task is started once more. If that one does not answer within 15 minutes either, the event is left out for both versions (`dropped.json`). No event is left out for any other reason. Departures from this protocol are written into `DEVIATIONS.md` when they happen.

## Rehearsal, on the twelve events of the last test

1. The question alone brought the latest quarter, or what is needed to work it out, for 4 companies. All 4 briefs had it already.
2. With the list of known files it brought it for 9. It failed for 凱基金, 擎邦 and 寶島科.
3. The same list for the planner's questions changed nothing: over six events 2 were answered in full, 23 in part and 11 not at all, with and without it. So only the fixed question gets it.
4. Three rewrites (華新, 科嶠, 合晶) use the quarter in the thesis.
5. One reader put the questions below to the twelve old briefs and the three rewrites. Six of the twelve pass. 華新, 科嶠 and 合晶 do not pass before and pass after. So the gap of six would shrink to three.

## Events

Twelve announcements dated 2026-11-03 to 2026-12-21, six of companies listed on the Taiwan Stock Exchange and six over the counter. Eight agents that do not see this protocol filled two slots each (`choose_*.txt`). The first twelve that keep the conditions are used, in the order of the slots. Three were passed over: 新亞 twice, a report of what a spokesperson said about the backlog, and 博盛半導體, which gives no amount. 京元電子 came after the twelfth. No issuer used in an earlier test here.

Where the title gives no figure for the size, the disclosed one is appended (X01 to X07, X12). The sites of the exchanges are added to the allowed domains, and the company's own site is the one in the official company profile. All titles, dates and amounts were read again on the page, and all listings in the official tables. Doubts, kept as they are:

- X08 陽明 gives number and size of the ships but no price, and is a news report of a board decision.
- X02 均豪 and X04 上品 give a ceiling. X11 美喆-KY has no contract yet. X10 大眾控 does not say how much of the capital is for capacity.
- X05 遠雄來 and X07 沛亨 buy from related parties. X06 潤德 corrects a subject line of the same day and does not name the customer.
- For X01 昇陽半導體 and X12 立盈 the size was not compared with a figure for yearly revenue.

## Outcomes, fixed in advance

1. **Does the brief rest on the latest quarter? (primary)** Two readers get every final brief without its version and answer three questions from the text alone: does it state an actual margin or profit of the company for the third quarter alone; does it compare that with the year before, the quarter before or the first half; does the thesis, the size of the effect, a scenario or a threshold use it. A brief passes if both readers say yes to the second and the third.
2. **Preference.** Each pair of briefs judged twice with the order reversed; a preference needs both to agree. Same question as in the earlier tests.
3. **Errors.** From each brief up to ten passages, drawn by the seed from those with a figure that speak of margins, profit, tax or earnings per share, read against the evidence and the official rows by a reader who sees one version of the event. Calling nine months a quarter, or a quarter nine months, is an error. Another agent marks every listed error `material`, `minor` or `rejected`. Counted are passages with a confirmed material error.
4. **Is what the new search reports on the page?** Every file that it brought is opened once more by another agent, who compares the figures of the summary with it.

## Decision rule

The change is recommended for merging only if all four hold:

1. Of the events whose old brief does not pass, at least a third pass in the new version, net of those that only the old one passes, and at least two.
2. `current` is preferred in at most one more event than `figures`.
3. `figures` has at most two more passages with a confirmed material error.
4. At most two files of the new search have a figure that the page contradicts.

In the rehearsal half of the gap closed. With a gap of six, a true rate of one half passes the first condition nine times in ten, and a rate of one in ten, which could be the whim of a rewrite, one time in nine.

If a condition fails, the change stays out of `main` and the result is recorded.

## Known weaknesses

- The primary outcome is close to what the change does. It shows that the quarter is found and used, not that the brief is right more often.
- Twelve events are few. A version that is exactly as good would fail the second condition about one time in three.
- The judges see the evidence of both briefs, and with it that one side has one search more.
- Only companies with a report in the tables were chosen, all for the same quarter. For all others nothing changes.
- Claude's page reader is refused by several sites. Codex's own web search may reach other pages.
- All agents are Claude models. Nothing is scored against what happens later.

## Size

About 110 agent calls: 8 for the events, 6 for collecting, up to 8 for copying rows, 12 drafts, 6 for the questions, 16 for second searches, up to 24 rewrites, 8 for judging, 8 for the primary outcome, 8 for the passages, 3 for verifying, 3 for opening pages again. The rehearsal took 17.
