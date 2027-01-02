# Honest log and background figures: the corrected version on new events

Written 2026-12-22, after the results of `../opened`. Frozen with code hashes and events before the first call.

## Question

In `../opened` the log became honest, but the judges preferred the old briefs six to three. Part of that had a cause: told that a related page is no answer, the searcher often left out what it had read, and the writer had a third fewer figures to measure the event against.

One sentence was added to the instruction. The searcher now also lists what it read that settles nothing but has figures to compare the event with, such as the whole company's revenue, profit, cash or debt, or an earlier period. These documents go to the writer as evidence. They still do not make a question count as answered.

Is the log still honest, and are the briefs now as good as before?

| Arm | Code |
|---|---|
| **current** | `main` at `8ea5995` |
| **opened** | this branch, with the added sentence |

Everything else is as in `../opened/PROTOCOL.md`: live events with the clock fixed at 2026-12-22 23:59:59 UTC, one shared collection, draft and list of questions per event, each question searched once by each version, separate rewrites, the last check of figures left out, answers from Claude agents replayed through the product code, no redraws. The same runner, tasks and models are used (`run.py` here only changes what is said below).

## Rehearsal

Four events of the first test (R02, R04, R06, R08) were searched again with the added sentence. Questions for which the writer got at least one figure: 19 of 24. The old version had 15 on the same questions and the first new version 6. Nothing else was changed after that.

## Events

Fourteen company announcements dated 2026-12-10 to 2026-12-22: five from Taiwan, two each from Japan, South Korea and Europe, three from the United States. Chosen by agents that do not see this protocol (`choose_TW.txt`, `choose_JK.txt`, `choose_EU.txt`), by the same conditions as before. No issuer used in an earlier test here.

Where the title gives no figure, the disclosed one is appended (S02, S07, S09, S11 to S14). The filing site of the issuer's exchange or regulator is added to the allowed domains. Doubts noted by the choosing agents, kept as they are:

- S03 仲琦: the report is written from the buyer's side.
- S04 大立光: a purchase of land and buildings, close to the 2% line.
- S06 JX金属: formal decision on an investment whose policy was announced in June 2026.
- S11 Norske Skog and S14 Venture Global: no value disclosed, the share of revenue is an estimate near the line.
- Revenue figures behind the size estimates come partly from the agents' memory.

## An agent that hangs

In the first test six of 24 search files hung, at least two of them on a permission prompt for opening a page, and three hung twice. The product has no such prompt. So this time an agent that has not answered 15 minutes after its start is stopped and its task is started once more. If that one does not answer within 15 minutes either, the event is left out for both versions (`dropped.json`). No event is left out for any other reason, and every restart is reported with its version.

## Outcomes

As before: empty answers, the share of asked items delivered, preference, and passages with a confirmed material error. Opening pages again is left out, because it found no wrong figure on 33 pages and the added sentence asks for nothing new to be claimed.

New: the number of questions for which the writer got at least one figure, counted by the program. The plain number of figures is reported too, but it depends on a few long documents.

## Decision rule

The change is recommended for merging only if all five hold:

1. `opened` has at most half as many empty answers as `current`.
2. The share delivered is at most 5 points lower.
3. The writer gets at least one figure for at most five questions fewer.
4. `current` is preferred in at most two more events than `opened`.
5. `opened` has at most five more passages with a confirmed material error.

If a condition fails, the change stays out of `main` and the result is recorded. There is no third try with a new wording on this basis.

## Known weaknesses

- Conditions 3 and 4 are strict for the number of events. Judged by the spread in the first test, a version that is exactly as good would fail one of them about one time in three. That is on purpose, because this is the second try.
- One search per question and version, so much of the difference between two briefs is luck.
- Leaving out events whose searches hang could favour the version that opens more pages. The restarts are therefore reported by version.
- The judges see the evidence of both briefs. They do not see the log of the second search.
- The remaining points of `../opened/PROTOCOL.md` apply here too: the program's look at failed pages is covered by unit tests only, several exchange sites refuse Claude's page reader, the first collection still counts unread pages as evidence in both arms, all agents are Claude models, and nothing is scored against what happens later.

## Size

About 120 agent calls: 3 for the events, 7 for collecting, 14 drafts, 8 for the questions, 28 for searches, 28 rewrites, 8 for judging, 12 for reading the questions, 8 for the passages, 3 for verifying.
