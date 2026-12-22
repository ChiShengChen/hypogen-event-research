# Does searching for the draft's own gaps, then rewriting, improve the long brief?

Written 2026-12-22 and frozen, with code hashes, before the first model call.

## Question

Supplying material has helped twice (`../collection_value`, `../followup_value`); rewording instructions has not (`../deep_brief_split`). The first collection starts from a headline and cannot know which figures the thesis will depend on. `refine` lets the draft say so: it names up to three open points, searches once for each, and rewrites the whole brief.

A second pass could help just by being a second pass. So there are three arms.

| Arm | What happens |
|---|---|
| **draft** | The brief as `/events/deep` writes it today |
| **reread** | The same draft, rewritten with the same rewriting instruction and no new material |
| **refine** | The same draft; the product's `refine` plans, searches and rewrites |

All three share the draft and its evidence. The product code runs unchanged; each model call is answered by a Claude agent and replayed.

- Events and drafts: the twelve events of `../deep_brief_split` and its `old` briefs, whose instructions are the ones in use.
- Search budget per question: two searches and two page opens, as the product's prompt says. Domains as in that test. Cutoff 2026-12-22 23:59:59 UTC.
- One answer per call, no redraws. If the plan is empty or nothing is found, the refine arm is the draft, as in production.
- Aliases: writing and searching `sonnet`; judging, auditing and verifying `opus`.

## Outcomes, fixed in advance

1. **Preference (primary).** refine vs draft, and refine vs reread, per event, judged twice with the order reversed; a preference needs both orders to agree. Same question to the judges as in `../deep_brief_split`. Each side is shown with the evidence it had. If refine does not beat reread by the margin below, reread vs draft is judged as well, to see whether the cheaper pass is worth having.
2. **Errors.** All 36 briefs, mixed and unlabelled, are read by two auditors against their own evidence. A third agent checks each listed error and marks it `material`, `minor` or `rejected`. One error found by both auditors counts once.
3. **Counts**: questions asked, sources found, evidence cited, length, model calls.

## Decision rule

**Recommend `refine`, and turn it on when a caller names public domains,** if it is preferred to draft and to reread by at least three events each, and has at most one more material error in total than draft.

The error condition is looser than in the two earlier tests, on purpose. There, any single extra error decided the outcome, although a brief holds dozens of calculations and the baseline had none. One in twelve briefs is within what two auditors would find or miss by chance. Two or more is not accepted.

Otherwise the option stays off by default and the result is stated in the README of the long brief.

## Known weaknesses

- Twelve events; a lead of three can be chance. The exact sign test is reported.
- These events were used for another test. Nothing was tuned on them: the instructions they compared were left as they were.
- The refine arm has more evidence. Judges see that, and auditors have more to compare it with.
- All agents are Claude models and stand in for Codex. No scenario is scored against what happens later.
- Production also has the SEC revenue table (PR #249), which this environment cannot download, so some gaps found here would already be filled there.

## Size

About 80 agent calls: 48 for planning, searching and writing, 16 for judging, 16 for errors.
