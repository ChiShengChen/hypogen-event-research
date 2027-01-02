# Does working back from the conclusion make the long brief better?

Written 2026-12-22. Frozen with code hashes and events before the first collection.

## Question

`../estimates` showed what goes wrong with estimates: several of them hang on one unsupported assumption, and their middle value then says nothing. In six of twelve briefs three or more estimates shared their decisive assumption, and the format won none of those six.

This change turns the question round. Each estimate names the result at which the conclusion would change, with the basis for that line. The program works out how far each assumption has to move, alone, to get there, and says whether the conclusion

- holds whatever the assumptions do within their ranges,
- can be overturned by one assumption within its range, and which one to check first, or
- needs several assumptions to lean the same way.

The writer is told to state conclusions as conditions when the assumption has no basis. The search for gaps goes first to the assumptions that could overturn a conclusion.

| Arm | Code |
|---|---|
| **current** | `main` at `6d6589d` |
| **turning** | this branch |

Each arm runs in full with its own code: draft, up to three gap questions, one search for each, rewrite. The first collection is made once per event and shared. After that the arms search for different things, which is part of what is tested.

- Every model call is answered by a Claude agent and replayed through the product code. One answer per call, no redraws. Writing, planning and searching use `sonnet`; judges, auditors and verifier use `opus`.
- To save calls, one agent answers up to four gap plans, or the searches of two events. Each brief has an agent of its own. Both arms are batched the same way.
- Search budget per question: two searches and two page opens, as the product's prompt says. Cutoff 2026-12-22 23:59:59 UTC.

## Events

Twelve company announcements dated 2026-12-08 to 2026-12-22, one per industry slot, that plausibly affect volume, price or cost. No issuer used in an earlier test here, and no industry slot of `../deep_brief_split`. First qualifying announcement found in each slot, chosen by agents that do not see this protocol.

Doubts noted by the choosing agents, kept as they are: HL Mando (K02) is announced by the Alabama governor, not the company; the customer's steel mill behind the Air Liquide contract (K04) has no final investment decision yet; Actelis (K05) is a renewal of about $0.4 million; Westbridge (K06) closes a sale announced in August; Atos (K07) is a renewal without a disclosed value; LEEF Brands (K08) is a small cannabis processor; Star Equity (K11) is a holding company whose housing unit won a $2.6 million order. Several of these events are small, so "too small to matter" can be the right answer. One agent wrote that its picks are early qualifying finds, not strictly the first seen.

## Outcomes, fixed in advance

1. **Preference (primary).** Each event judged twice with the order reversed; a preference needs both orders to agree. Same question as in the four earlier tests of the long brief.
2. **When to change one's mind (secondary).** Asked last and separately: which brief tells the reader more clearly at what value of which figure to change the view.
3. **Errors.** All 24 briefs, mixed and unlabelled, are read by two auditors against their own evidence. A third agent checks each listed error and marks it `material`, `minor` or `rejected`. One error found by both auditors counts once.
4. **Counts by the program**: estimates worked out, verdicts, figures without a stated origin, documents found, model calls, length.

## Decision rule

**The change is recommended for merging only if it is an improvement:** `turning` is preferred in at least three more events than `current`, and has at most one more material error in total.

If it is not, it stays out of `main` and the result is recorded. The secondary outcome cannot rescue it.

## Known weaknesses

- Twelve events, one brief per arm. A lead of three can be chance; the exact sign test is reported.
- The new briefs have extra lines, so the arms cannot be hidden. Judges are not told which is new.
- The secondary question is close to what the change adds, and so favours it.
- The searches differ between arms, so a win or loss can come from what was found.
- All agents are Claude models and stand in for Codex. No estimate is scored against what happens later.

## Size

About 91 agent calls: 6 for collecting, 48 for writing, 6 for plans, 12 for searches, 8 for judging, 11 for errors.
