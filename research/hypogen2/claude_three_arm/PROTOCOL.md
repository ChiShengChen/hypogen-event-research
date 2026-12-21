# Three-arm comparison on Claude models: protocol fixed before generation

Written 2026-12-22 before any model output existed for these events. Results are in `RESULTS.md`.

## Why this run differs from the earlier pilots

The earlier pilots (`goal_fresh_blind`, `goal_budgeted_blind`, `goal_three_arm`) used `gpt-6.2-astra` through the Codex CLI. That quota was exhausted, so this run uses Claude models. Its numbers are not comparable with the Astra pilots: the generator, the judge and the calling mechanism all changed.

- **Generator**: the agent tool's `sonnet` alias. **Judge**: its `opus` alias, a different model from the generator but the same family. The tool does not report which model an alias resolves to. A probe agent on each alias, asked to copy what its own system prompt says, answered `claude-sonnet-5-6` and `claude-opus-5-6`, both with a stated knowledge cutoff of October 2026. These are self-reports.
- **Calling mechanism**: the Claude CLI was not signed in inside the container (`claude -p` returned an authentication error). Each model call is therefore one fresh agent that reads one prompt file and writes one response file. The agent is told to use nothing but that file and not to search. Tool use cannot be technically disabled in this setup, so compliance rests on the instruction; the number of tool calls each agent made is recorded.
- **No structured-output enforcement**: the Codex CLI enforced the response schema. Here each agent checks its own answer with `validate.py`, which tests JSON validity, the schema and the length cap only, and may rewrite to fix format or length, with at most three runs of the check. It never sees the screening rules.

The wrapper given to a generating agent, identical for every arm except the name of the format check (`card` for the direct arm, `batch` plus the schema path for the two Hypogen arms):

```
Read the file /home/claude/bench/run/<token>.txt. It is a complete, self-contained task: instructions, input data and a response JSON schema.

Write your answer, one JSON object only (UTF-8, no markdown fences, no commentary), to /home/claude/bench/run/<token>.response.json.

Rules:
- Use only what is in that file. Do not search the web. Do not read, list or open any other file or directory.
- The JSON text must be at most 3,200 characters.
- After writing, run exactly: python3 /home/claude/bench/run/validate.py <card|batch> /home/claude/bench/run/<token>.response.json [schema path]
- If it prints anything other than OK, fix only the format or length problems it lists, rewrite the file and run it again. At most 3 runs of the check in total.
- Finish by replying with exactly `DONE <k>` if the last run printed OK, otherwise `FAILED <k>`, where k is the number of times you ran the check.
```

`<token>` is a random name, so a file name says nothing about the arm or the event.

## Arms and common input

- **old**: `main` after PR #237 (commit prefix `99dc4c66c5`), unchanged, in a separate checkout.
- **new**: this branch (zero-boundary fix in `profit_flip`, tenths parsing, scale-equivalent money matching, check-design guidance in the generation prompt).
- **native**: one direct card with the same instruction wording as the native arm of the earlier pilots.

All three arms receive the identical frozen packet per event: the announcement's headline as event text and one short excerpt as evidence `E1`, with URL and publication date. `freeze` aborts if the old and new trees build different packets or different response schemas. Old and new differ in prompt and in screening; native has no screening.

## Events

Twelve issuer announcements, one per industry slot, published between 2026-09-30 and 2026-12-21. An agent with web access took the first qualifying announcement it found for each of twelve fixed industry slots; a second agent re-checked every record against its source. Selection ignored which validator rule an event might exercise. Four excerpts were additionally read by me in the rendered source page. See `SOURCE_AUDIT.md`.

None of these issuers was used in the earlier blind pilots, and none of the events is older than twelve weeks, so no one-year outcome exists yet for any of them. They are not all later than the models' knowledge: with a stated cutoff of October 2026, seven events (C01, C02, C03, C05, C07, C08, C10; dated 2026-09-30 to 2026-10-29) fall in or before the cutoff month and may have been seen in training. Five (C04, C06, C09, C11, C12; dated 2026-11-02 to 2026-12-21) are later. Any such knowledge is shared by all three arms, since they use the same generator.

## Budget

One generation per arm and event. No response is redrawn. If an agent call ends without having written a response file because the call itself failed, it is launched once more; a call that wrote any response file is never repeated, whatever it contains.

Every arm has the same hard cap of 3,200 characters on the raw JSON answer, about the size of the earlier 2,048-token threshold for this output style (1.5 characters per output token in `goal_three_arm`). The cap is checked by `validate.py` before the agent finishes and re-checked in `budget_ledger.json`. Per-call model token counts are not available from this mechanism. `RESULTS.md` reports response characters, runs of the format check and tool calls per arm; the agent-level token totals are dominated by the agent's own fixed overhead and are recorded only for completeness.

The instruction lengths differ by design (the Hypogen prompt is long, the native one is two sentences), so input size is not equal. Information is equal; output size is capped equally.

## Judging

Three pairs: new vs old, new vs native, old vs native. For each pair, every event where both arms have a usable card is shown twice with A and B exactly reversed, to two separate judge agents. A judge sees the event packet and two six-field cards, no arm names. A preference counts only if both orders agree and neither is a tie; otherwise the pair is undecided. Events with a missing card are listed, not scored. Votes are frozen before decoding.

The six-field projection (question, mechanism, rival, expected, alternative, check) drops Hypogen's extra notices, including the new currency notice, exactly as in the earlier pilots. A Hypogen card's `check` field is assembled from four fields and so has a recognisable shape next to a native card; the judge is not told what either shape means.

## Analysis fixed in advance

1. The three pairwise tallies over all scorable events.
2. The same tallies for the five events dated after October 2026, as a check on the seven that may have been in training. Five events is too few to conclude anything alone.
3. **Cross-replay**, without any model call: each Hypogen arm's saved raw response replayed through the other tree's screening, to separate the screening change from the prompt change and from sampling.
4. Which rule rejected each candidate.

## What this cannot show

Twelve events, one draw per arm, judges from the same model family, no human rating and no realised outcome. A preference is not accuracy, and a proposed public check has not been looked up. Absence of a difference in a sample this small is not evidence of no difference.
