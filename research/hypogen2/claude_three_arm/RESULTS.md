# Three-arm comparison on Claude models: results

Run on 2026-12-22. Protocol in `PROTOCOL.md`, events in `SOURCE_AUDIT.md`. Twelve events, one generation per arm and event, 3,200-character cap, judged twice per pair with A and B reversed.

The arms: **old** is `main` after PR #237. **new** is this branch at the commit that `freeze.json` hashes. **native** is one direct card from the same model. Generation used the `sonnet` agent alias and judging the `opus` alias; probe agents reported `claude-sonnet-5-6` and `claude-opus-5-6`. These numbers are not comparable with the earlier pilots on `gpt-6.2-astra`.

## Outcome

| | old | new | native |
|---|---|---|---|
| Events with a usable card | 8 of 12 | 11 of 12 | 12 of 12 |
| Candidates generated | 26 | 27 | 12 cards |
| Rejected: figure not in the cited excerpt | 9 | 5 | no screen |
| Rejected: no excerpt cited | 4 | 5 | no screen |

| Pair | Scored | First arm preferred | Second arm preferred | Undecided | Not scored |
|---|---|---|---|---|---|
| new vs old | 7 | 0 | 4 | 3 | 5 |
| new vs native | 11 | 0 | 9 | 2 | 1 |
| old vs native | 8 | 0 | 7 | 1 | 4 |

A pair is scored when both arms have a card. A preference needs both orders to agree. Events not scored: C03 (new has no card), C04, C10, C11 and C12 (old has no card).

On Claude models, as on Astra before, neither Hypogen arm was preferred to the direct card in any event. The branch produced a card for three more events than `main`, but where both had a card the judges preferred `main`'s card four times and the branch's never.

## The five events dated after October 2026

Seven of the twelve events fall in or before the models' stated knowledge-cutoff month. For the five later ones (C04, C06, C09, C11, C12):

| Pair | Scored | First arm | Second arm | Undecided |
|---|---|---|---|---|
| new vs old | 2 | 0 | 0 | 2 |
| new vs native | 5 | 0 | 4 | 1 |
| old vs native | 2 | 0 | 1 | 1 |

The direction is the same as in the full set. Five events cannot carry a conclusion alone.

## What the judges saw

The judged card is the six-field projection. Its length differs sharply between arms:

| | old | new | native |
|---|---|---|---|
| Raw response, characters (min / mean / max) | 1,384 / 1,651 / 2,177 | 1,400 / 1,716 / 2,359 | 968 / 1,102 / 1,289 |
| Judged card, characters (min / mean / max) | 109 / 168 / 204 | 158 / 201 / 245 | 885 / 1,018 / 1,199 |

No response reached the 3,200-character cap. A Hypogen arm writes more than the native arm in total, spread over two or three candidates of 22 fields each; the judge sees about a tenth of it. The native arm spends everything on the one card that is judged. The comparison is equal in information and in output cap, and unequal in how much of the output reaches the judge. That is a property of the pipeline as it is evaluated here, and the simplest reading of why it keeps losing.

The judges' stated reasons fit this. Against the native card they most often said that the Hypogen card rests on one metric, that its threshold is too weak (`> 0 MW`) or too strict (`0%`), or that the mechanism is a formula without a reason. For the native card they cited the separation of several competing explanations and a check for each. Between the two Hypogen arms, the four preferences for `main` (C01, C05, C07, C08) all concern the branch's card using a company-wide or compound condition where `main` asked one question tied to the event. The check-design guidance added to the branch's prompt asks for linked observations and for a question that is more than a lookup; in this sample it did not help and may have hurt. One draw per event cannot separate that from chance.

## Screening or prompt?

`cross_replay.json` replays each saved response through the other arm's screening, without a model call.

| Responses written under | Cards under `main` screening | Cards under branch screening |
|---|---|---|
| `main` prompt | 8 | 9 |
| branch prompt | 10 | 11 |

The screening change is worth one card in either set (C10, where 「10.55 億美元」 restates "$1.055 billion"). The remaining gap of two cards is between the prompts, or chance. In 21 of 24 replays both screens select the same card. For the `main`-prompt response to C07, the branch screen accepts and then selects a different candidate (「1.2億英鎊」 for "£120 million").

Of the two numeric fixes prepared from the earlier pilots, the amount match changed outcomes here (three candidates); the leading-zero rule for `profit_flip` changed none. Zero conditions appeared instead after their label (「利差 >0 個百分點」), which the measured commit did not cover.

## After the run

The measured commit is not the final state of this branch. Three rounds of independent review found that its amount matching, and later versions of both numeric rules, accepted figures that the evidence does not support. Both rules were rebuilt to fail closed; `REPAIRS.md` gives the account. The check-design guidance in the branch's prompt was removed as well, so the final generation prompt is `main`'s. The branch-prompt rows below describe responses to the removed prompt. No response was regenerated; the replay shows the effect of screening only, and `post_run_replay.json` records it for the 24 saved Hypogen responses:

| Responses written under | Cards at the measured state | Cards under the final code | Same card as judged |
|---|---|---|---|
| `main` prompt (measured with `main` screening) | 8 | 11 | 7 |
| branch prompt | 11 | 12 | 10 |

Under the final code the branch prompt has a card for every event. New or different cards: C03 and C08 (branch prompt); C04, C07, C10 and C12 (`main` prompt). C11 (`main` prompt) still has none. **None of these cards was judged.** The preference tables above describe the measured commit only.

Across all 146 saved candidates of the four Astra pilots and this run, the numeric and citation screen rejects 47 on `main`, 31 at the measured commit and 27 under the final code. No candidate accepted by `main` or by the measured commit is rejected by the final code.

## Record of the calls

All 36 generating agents and all 6 judging agents reported that their answer passed the format check on the first run (`agent_calls.json`). Each agent made two or three tool calls, which is what reading the prompt, writing the answer and running the check take. No call was repeated.

The judging agents were given the same wrapper as the generating agents without the length rule: read `j<n>.txt`, write a JSON array to `j<n>.response.json`, run `validate.py votes` on it with the event ids, fix format only, at most three runs of the check.

`tests/test_historical_covariance.py::test_replay_and_posthoc` fails in this container on unmodified `main` as well: it compares floating-point results for exact equality with a saved file, and here 77 values differ by at most 3e-10 relative. The rest of the suite passes; the count is in the pull request.

## Limits

Twelve events, one draw per arm, two judge calls per pair, judges from the same model family as the generator, no human rating, no realised outcome. A preference is not accuracy and no proposed check was looked up. An agent is told to use only its prompt file; that cannot be enforced, only recorded through its tool-call count. The seven earlier events may have been seen in training by both models, equally for all arms.
