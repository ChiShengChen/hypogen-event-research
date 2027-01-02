# Do the margins and earnings of the latest report help a long brief?

Written 2026-12-23. Frozen with code hashes and events before the first call.

## Question

In the last test (`tw_open_data/RESULTS.md`) the briefs on Taiwanese companies got monthly revenue and the number of shares from official tables. Two events were then decided by which version's search had found a gross margin (根基, 長興). The same site has tables with the income statement of the latest report.

What changes, for live long briefs only: for each Taiwanese company that the brief already looks up, the program adds a second paragraph with the year so far: revenue, gross margin, operating costs, operating income, non-operating items, tax rate, net income, and earnings per share. It also sets the monthly revenue since the report against the average month within it.

- **The tables hold only the year to date**, here January to September 2026. There is no single quarter and no year before, and the paragraph says so.
- Listed and over-the-counter companies are covered. Most emerging companies report twice a year, so the current table lacks them; the paragraph on revenue then says why.
- Nothing about the searches changes and no model call is added.

| Arm | Code |
|---|---|
| **current** | `main` at `70c3c64`: monthly revenue and shares |
| **figures** | this branch: the same and the latest report |

- Both arms run as live events with the clock fixed at 2026-12-22 23:59:59 UTC. They share the first collection, whose instructions are the same in both. Draft, questions, second searches and rewrite are separate.
- The shell of this environment cannot reach the site. Agents copy the rows of the named companies through the page reader, and the program hands them to the product code in the form of the official files. The format check recomputes what the figures of a row prove about each other, and compares the three tables that carry the same report.
- For one file, the full income statement of over-the-counter companies, the page reader has only an error page. The product code gets the same error page and takes the two short tables instead, which lack operating costs and the tax rate. So these companies test the fallback.
- The SEC step cannot run here, and the last check of the figures is the same code in both arms. Both are left out.
- Every model call is answered by a Claude agent and replayed through the product code. One answer per call, no redraws. Writing, planning, searching and copying use `sonnet`; judges, readers and verifiers use `opus`.
- One agent collects for two events, answers up to four question lists of one version, or does the second searches of one event and version. Each brief has an agent of its own.
- Web tasks may only open addresses that a search or an opened page gave. If a page is refused, the agent goes on without it.
- An agent that has not answered 15 minutes after its start is stopped and its task is started once more. If that one does not answer within 15 minutes either, the event is left out for both versions (`dropped.json`). No event is left out for any other reason, and every restart is reported with its version.

## Rehearsal

Three drafts on events of the last test (根基, 慧洋-KY, 欣銓) with real rows. All three use the margins, none calls the nine months a quarter, and one works out from them that the operating margin rose by ten points in October and November.

## Events

Twelve announcements dated 2026-11-10 to 2026-12-22: seven of companies listed on the Taiwan Stock Exchange, five over the counter. Chosen by agents that do not see this protocol (`choose_*.txt`), in two rounds. The first asked for one event per industry since 1 December and filled four slots; its other picks were replaced because they missed the date, the market, or were no announcement of the company. The second asked for kinds of events since 10 November. It filled all eight slots. No issuer used in an earlier test here.

Where the title gives no figure for the size, the disclosed one is appended (W01, W03, W08 to W12). The sites of the exchanges are added to the allowed domains, as a user of the product would do, and the company's own site is the one in the official company profile. All titles, dates and amounts were read again on the page, and all listings in the official tables. Doubts, kept as they are:

- W03 大統益: about 1.9% of yearly revenue, slightly under the 2% that was asked for. W02 凱基金 and W11 國統: the comparison with yearly revenue was not checked.
- W05 亞翔: the filing is that of its customer. W12 寶島科 buys a related company. W04 敬鵬 raises the capital of a subsidiary that it owns. W07 華新 sells shares of another listed company.
- W01 閎暉 gives a provisional estimate. W06 旺宏 and W09 合晶 add up orders of several months.

## Outcomes, fixed in advance

1. **Does the brief carry the event through to the real profit (primary)?** Two readers get every final brief without its version and answer three questions from the text alone: does it state an actual gross, operating or net margin for the third quarter, the first nine months or later; does it turn the event into gross profit or profit with actual margins or costs; does it set the effect on profit or earnings per share against the actual profit or earnings per share, as a share or multiple. Assumed figures and those marked as background do not count. Counted are briefs for which both readers say yes to the first and the third question.
2. **Preference.** Each pair of briefs judged twice with the order reversed; a preference needs both to agree. Same question as in the earlier tests of the long brief.
3. **Errors.** From each brief up to ten passages, drawn by the seed from those with a figure that speak of margins, profit, tax or earnings per share. Each is read against the evidence and, for both versions, against the official rows, by a reader who sees one version of the event. Calling the nine months a quarter is an error. Another agent marks every listed error `material`, `minor` or `rejected`. Counted are passages with a confirmed material error.

The program also reports: paragraphs added and cited, estimates that use them, what became of the questions, length, model calls.

## Decision rule

The change is recommended for merging only if all three hold:

1. `figures` has at least four more briefs that pass the primary outcome.
2. `current` is preferred in at most one more event than `figures`.
3. `figures` has at most two more passages with a confirmed material error.

If a condition fails, the change stays out of `main` and the result is recorded.

## Known weaknesses

- The primary outcome is close to what the new paragraph gives. It shows that the writer uses it, not that the brief is right more often.
- Twelve events are few. A version that is exactly as good would fail condition 2 about one time in three.
- The judges see the evidence of both briefs, and with it that one side has the income statement.
- Only Taiwanese companies whose latest report is in the tables were chosen. For all others nothing changes.
- Claude's page reader is refused by several sites, and a permission check of this environment refuses some more. Codex's own web search may reach other pages, in both arms.
- All agents are Claude models. Nothing is scored against what happens later.

## Size

About 135 agent calls: 8 for the events, 6 for collecting, 3 to 6 for revenue and profiles, 3 to 5 for the reports, 24 drafts, 12 for the questions, 24 for second searches, 24 rewrites, 8 for judging, 8 for the primary outcome, 8 for the passages, 3 for verifying.
