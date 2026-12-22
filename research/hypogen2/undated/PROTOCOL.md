# Does the long brief get better when official documents without a date count?

Written 2026-12-22. Frozen with code hashes and events before the first collection.

## Question

Until now a source counted only if it showed its publication date. In `../two_angles` 33 of 101 questions went unanswered, and in 13 of those the searcher had read an official page and left it out for that reason. The Taiwanese company in that test got nothing at all, although its annual report was open.

The rule keeps later information out of tests on past events. For an event analysed as it happens it only loses data. This change, for live long briefs only:

- the searcher may return an official document without a date if it gives the period that the document itself states; a document that states neither is still refused;
- such evidence starts with 「文件未標示發布日期，內容期間：……」, its date is shown as unknown, and the writer is told that it speaks for that period only;
- a later round may add something new from the same undated document, since one summary seldom covers an annual report.

| Arm | Code |
|---|---|
| **current** | `main` at `c37808c` |
| **undated** | this branch |

- Both arms run as live events with the clock fixed at 2026-12-22 23:59:59 UTC. Otherwise each uses its own code and instructions: draft, three questions from each side, one search per question, rewrite.
- The first collection is made once, with the new instruction. `current` gets only its dated documents. Where it holds no undated document, both arms share the draft and the questions, because those calls are identical. The second searches are always separate.
- Every model call is answered by a Claude agent and replayed through the product code. One answer per call, no redraws. Writing, planning and searching use `sonnet`; judges, auditors and verifier use `opus`.
- One agent answers up to four gap plans, or the searches of two events. Each brief has an agent of its own.
- Search budget per question: two searches and two page opens, as the product's prompt says.

The change was tried on two events of `../two_angles` (金居 and Hanwha Ocean): one collection and two drafts, read for sense. They are not used here.

## Events

Twelve company announcements dated 2026-12-08 to 2026-12-22: six from Taiwan in six industries, two each from Japan, South Korea and Europe. That is where dates are often missing; for American filings little should change. Chosen by agents that do not see this protocol (`choose_TW.txt`, `choose_TW2.txt`, `choose_JKE.txt`). No issuer used in an earlier test here. The announcement states a figure for its size, about 2% of yearly revenue or more as far as the agent can tell.

Three first picks for Taiwan were replaced before the freeze, on form: for 中航 and 大亞 the date could not be confirmed, and for 大成 the text was a report of an investor meeting. A third agent filled those slots. An earlier agent for the Taiwanese slots was stopped while it waited for a permission; it had given no answer. Its replacement read search results only, opened one page against its instruction, and went over its search budget in several slots.

Where the title gives no figure, the disclosed one is appended (M01, M02, M04, M08, M11, M12). Doubts noted by the choosing agents, kept as they are:

- M02 緯創 is about 1% of revenue, below the line. M12 TOMRA is just above it and has no price.
- M03 竣邦: the plant in Vietnam was reported in February 2026; the capital increase is new. M08 NITTOKU and M09 POSCO Future M follow on from earlier contracts, and M09 replaces a much larger one.
- M06 裕慶 plans a purchase worth nearly four times its yearly revenue.
- M07 Torigoe was read in a news report, not in the company's release.
- Revenue figures behind the size estimates come partly from the agents' memory.

The filing site of the issuer's exchange or regulator is added to the allowed domains, as a user of the product would do.

## Outcomes, fixed in advance

1. **Preference (primary).** Each event judged twice with the order reversed; a preference needs both orders to agree. Same question as in the earlier tests of the long brief.
2. **Errors.** The 24 briefs, mixed and unlabelled, are read by two auditors against their own evidence. New in this round: presenting undated evidence as current, or never giving its period, is an error. A third agent checks each listed error and marks it `material`, `minor` or `rejected`. One error found by both auditors counts once.
3. **Which evidence decided.** Judges name up to three pieces of evidence that the win rests on. The program looks up whether they are undated.
4. **Counts by the program**: questions asked and answered, dated and undated documents, model calls, figures without a stated origin, length. Preference is also shown for Taiwan and for the other markets, without a rule attached.

If both arms end with the same evidence, the rewrite is the same call and the same brief. That event is counted as "same brief", not judged.

## Decision rule

**The change is recommended for merging only if it is an improvement:** `undated` is preferred in at least three more events than `current`, and has at most one more material error in total.

If it is not, it stays out of `main` and the result is recorded.

## Known weaknesses

- Twelve events, one brief per arm. A lead of three can be chance; the exact sign test is reported.
- `current` does not get a first collection of its own. Under its own instruction the searcher might have used the budget for another dated document.
- The second searches are separate, so a win or loss can also come from what else they found.
- Judges see each brief's evidence, and undated evidence is marked. They are not told which arm is new.
- The events are chosen where the rule should matter. The result does not carry over to American issuers.
- Claude's page reader is refused by several exchange sites. Codex's own web search may reach other pages, in both arms.
- All agents are Claude models. No estimate is scored against what happens later.

## Size

About 95 agent calls: 6 for collecting, up to 48 for writing, about 9 for plans, 24 for searches, 8 for judging, 11 for errors.
