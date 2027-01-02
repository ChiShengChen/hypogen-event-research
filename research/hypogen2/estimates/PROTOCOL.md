# Do estimates with stated assumptions, shown apart from disclosed figures, cost the long brief any quality?

Written 2026-12-22 and frozen, with code hashes, before the first model call.

## Question

The owner asked for two things: the engine should be able to estimate a size when a figure is missing, and such estimates should carry their own mark and be shown apart from figures with a source. The code now has the model list inputs and a formula; the program does the arithmetic, checks that every input called "disclosed" is printed in the cited evidence, and marks the result 【劇本推估 S1】 wherever the text uses it.

`../deep_brief_split` tried labelled estimates as an instruction and found no gain and one arithmetic error that mattered. In `../brief_refine` both errors that mattered were in estimates resting on an assumption. This format is meant to make such estimates usable and checkable. Being wanted for that reason, it does not have to win on preference. It must not lose.

| Arm | What it is |
|---|---|
| **current** | The `refine` briefs of `../brief_refine`: the long brief as production writes it before this change |
| **estimates** | The same two passes with the new format: a draft from the same first evidence, then a rewrite with the same new evidence |

- Same twelve events and the same evidence for both arms. No new searches: the documents each second pass found are reused, so the arms differ only in the instruction and the output format.
- The product code runs unchanged. Each model call is answered by a Claude agent (`sonnet`) and replayed. One answer per call, no redraws.
- Judges, auditors and verifier use `opus`.
- Both arms are rendered by the same current code. The program's own check at the end of a brief is not shown to anyone.

## Outcomes, fixed in advance

1. **Preference.** Each event is judged twice with the order reversed; a preference needs both orders to agree. Same question as in the two earlier tests.
2. **Clarity.** In the same answer, asked last and separately: in which brief is it easier to tell what the company disclosed from what is estimated on an assumption. Both orders must agree.
3. **Errors.** All 24 briefs, mixed and unlabelled, are read by two auditors against the evidence. A third agent checks each listed error and marks it `material`, `minor` or `rejected`. One error found by both auditors counts once. The current arm is audited afresh, by the same auditors.
4. **Counts by the program**, for both arms with the same code: figures without a stated origin; for the new arm also estimates that could be worked out, inputs called disclosed that the evidence does not print, and prose that misquotes an estimate.

## Decision rule

The format becomes the only format of the long brief if all three hold:

- `current` is not preferred in three or more events more than `estimates`;
- `estimates` has at most one more material error in total;
- `estimates` is judged clearer in at least three more events than `current`.

Otherwise it becomes an option that is off by default, and the README says why. If `estimates` leads on preference by three or more, that is reported as a gain, with the exact sign test.

## Known weaknesses

- Twelve events, already used in two tests. I had read the errors found in them before writing the new instruction. The instruction names no event and uses no example from them; it was tried on three events of `../collection_value` instead. Fresh events would be cleaner.
- The arms cannot be hidden: one has a section the other lacks. Judges are not told which is new.
- The clarity question invites the answer that the more visibly structured brief is clearer.
- In production the plan for the second search will see the draft's assumptions, and may search differently. That is not tested here.
- All agents are Claude models and stand in for Codex. No estimate is scored against what happens later.

## Size

About 43 agent calls: 24 for writing, 8 for judging, 11 for errors.
