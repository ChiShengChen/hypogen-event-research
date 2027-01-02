# Does asking from a second side make the long brief better?

Written 2026-12-22. Frozen with code hashes and events before the first collection.

## Question

After the draft, the current version names up to three gaps, searches once for each and rewrites. `../turning_point` showed that what is found decides which brief is better: in eight of ten decided events the winner's reason rested on a document that only the winner had, and two sets of three questions brought back mostly different pages.

This change adds a second set of up to three questions. The first set asks what the draft needs to size the event. The second is asked by an opponent: which published fact would most likely prove the draft wrong, looking at the present state of the company and its counterparty rather than at the terms of the event. Both sets are searched, then the brief is rewritten once.

| Arm | Questions | Code |
|---|---|---|
| **current** | three from the first side | `main` at `3ff6f8a` |
| **angles** | three from the first side, three from the opponent | this branch |
| **same** | three from the first side, then three more from the first side | this branch with one prompt exchanged (`arm.py`) |

`same` makes exactly as many calls as `angles`. It tells a second side apart from simply asking more.

- All arms share the first collection, the draft, the first three questions and their searches, because those calls are identical. They differ only in the second set of questions, what it finds, and the rewrite.
- Every model call is answered by a Claude agent and replayed through the product code. One answer per call, no redraws. Writing, planning and searching use `sonnet`; judges, auditors and verifier use `opus`.
- One agent answers up to four gap plans, or the searches of two events. Each brief has an agent of its own. All arms are batched the same way.
- Search budget per question: two searches and two page opens, as the product's prompt says. Cutoff 2026-12-22 23:59:59 UTC.

The opponent's prompt was written after reading the results of `../turning_point` and tried once on its twelve events, where only the questions were read. Those events are therefore not used here.

## Events

Twelve company announcements dated 2026-12-08 to 2026-12-22, one per industry slot, chosen by agents that do not see this protocol (`choose_A.txt`, `choose_B.txt`, `choose_C.txt`). No issuer used in an earlier test here, and no industry slot of the last two tests. New in this round: the announcement must state a figure for its size, about 2% of yearly revenue or more as far as the agent can tell, because in the last test several events were too small to tell the briefs apart. Three slots look first among companies listed in East Asia.

Two first picks missed a condition that cannot be waived: Air Europa is not listed, and CNH's announcement was dated 2026-11-09. A third agent filled those two slots before the freeze (`choose_C.txt`). Doubts noted by the choosing agents, kept as they are:

- L01 Willis Lease and L04 PowerX state units or capacity but no value; L02 Ashok Leyland states 593 buses. Their share of revenue is estimated.
- L07 Samsung Biologics is about 1.7% of revenue, below the line, and its title is that of a press article.
- L02, L05 Hanwha Ocean, L08 金居 and L10 GEN Restaurant were read on a news site or a copy, not on the company's own page.
- L08 makes copper foil, a material for circuit boards. L09 BEML makes mining and construction machines, but this order is for military trucks. Its filing could not be opened and is titled only "Order Receipt Announcement", so the disclosed product and value were added to the text.
- One agent went about one search over its budget in two slots.

For issuers listed outside the United States the filing site of their exchange or regulator is added to the allowed domains, as a user of the product would do.

## Outcomes, fixed in advance

1. **Preference, angles against current (primary).** Each event judged twice with the order reversed; a preference needs both orders to agree. Same question as in the earlier tests of the long brief.
2. **Preference, angles against same.** Judged the same way by other agents.
3. **Errors** in `current` and `angles`. The 24 briefs, mixed and unlabelled, are read by two auditors against their own evidence. A third agent checks each listed error and marks it `material`, `minor` or `rejected`. One error found by both auditors counts once.
4. **Which evidence decided.** Judges name up to three pieces of evidence that the win rests on. The program looks up which set of questions brought them in.
5. **Counts by the program**: questions asked and answered, documents found, model calls, figures without a stated origin, length.

If two arms end with the same evidence, the rewrite is the same call and the same brief. That event is counted as "same brief", not judged.

## Decision rule

**The change is recommended for merging only if it is an improvement:** `angles` is preferred in at least three more events than `current`, and has at most one more material error in total.

If it is not, it stays out of `main` and the result is recorded.

The second comparison cannot rescue it. If `same` is preferred in at least three more events than `angles`, that is reported as a reason to ask more from the first side instead, which would need its own test. If neither leads by three, the gain may come from the number of questions alone, and that is said.

## Known weaknesses

- Twelve events, one brief per arm. A lead of three can be chance; the exact sign test is reported.
- `angles` and `same` have more evidence, and judges see each brief's evidence. Judges are not told which arm is new, but more evidence is visible.
- The errors of `same` are not audited, to save calls.
- `angles` costs up to four more model calls per brief than `current` (13 instead of 9). The rule does not weigh that.
- All agents are Claude models and stand in for Codex. No estimate is scored against what happens later.

## Size

About 110 agent calls: 6 for collecting, 48 for writing, 9 for plans, 18 for searches, 16 for judging, 13 for errors.
