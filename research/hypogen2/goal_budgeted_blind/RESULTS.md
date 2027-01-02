# Original-release Hypogen versus native pilot

Event corpus SHA-256 `41c12c13fb6ad4f407b905bf784aa0eebe176dfa72d3e6c01943d053c0fa2023`; model, CLI, source hashes and protocol frozen before generation in `freeze.json`. Both methods received the same original announcement title and short verbatim source fragment, URL and date; collection and `as_of` were 2026-12-22. Archived paraphrases and later outcomes were not supplied. This is retrospective, not a real-time forecast; models may have seen later information during training. A source excerpt supports only its literal text, not the existence of proposed public metrics. See `SOURCE_AUDIT.md` and `dedup.json` for limited source and novelty checks.

## Raw quality: all available cards, including over-budget outputs

Native cards: 12/12; Hypogen cards: 11/12. On 11 comparable pairs: native 11, Hypogen 0, undecided 0; 1 cases have a missing card. These are same-model preferences on a convenience sample, not evidence of human preference, verified public availability, realized prediction quality or statistically established superiority.

## Precommitted common qualification — not an execution or spending cap

A qualifying output requires one completed call, input ≤18,000 tokens and output ≤2,048 tokens per arm plus a usable card. These thresholds were fixed before generation and are checked after each call. Cached input is already included in input. Both arms may actually consume more: no hard provider token cap or equal-dollar budget was available. Over-limit cards remain in raw quality evaluation, with all usage recorded.

Across 12 events: both arms qualified 8; native only 4; Hypogen only 0; neither 0. Within the both-qualified subset: native 8, Hypogen 0, undecided 0. Missing cards and any input/output overages remain explicit below; absence is not a model-judge win.

| ID | Issuer | Native eligibility / input / output | Hypogen eligibility / input / output | Full-sample reversed votes |
| --- | --- | --- | --- | --- |
| P01 | Chipotle Mexican Grill | eligible / 15301 / 537 | output_over_limit / 17209 / 2302 | native, native → native |
| P02 | Unity Technologies | eligible / 15298 / 529 | eligible / 17204 / 1906 | native, native → native |
| P03 | Kinaxis | eligible / 13769 / 515 | eligible / 15679 / 1315 | native, native → native |
| P04 | ChargePoint | eligible / 13758 / 516 | eligible / 15664 / 1350 | native, native → native |
| P05 | Etsy | eligible / 13748 / 563 | no_usable_card / 15654 / 1913 | not scored: a card missing |
| P06 | Micron Technology | eligible / 13790 / 540 | output_over_limit / 15698 / 2197 | native, native → native |
| P07 | Beyond Meat | eligible / 13756 / 529 | eligible / 15664 / 1244 | native, native → native |
| P08 | Sonos | eligible / 13753 / 520 | eligible / 15661 / 1304 | native, native → native |
| P09 | Church & Dwight | eligible / 13770 / 536 | output_over_limit / 15678 / 2152 | native, native → native |
| P10 | Chewy | eligible / 13759 / 588 | eligible / 15667 / 1384 | native, native → native |
| P11 | AAON | eligible / 13771 / 508 | eligible / 15677 / 1999 | native, native → native |
| P12 | Marqeta | eligible / 13751 / 495 | eligible / 15657 / 1228 | native, native → native |

Each pair has identical full event packet and exactly reversed A/B cards. Only identical non-tie votes count as a preference; ties or disagreements are undecided. Blinding does not remove style cues or model bias. The two same-model judge calls are not independent human experts.

## Token usage and timing

| Arm | Cards | Completed turns | Input | Cached input (subset) | Output | Sum of per-call seconds | Missing usage records |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| native | 12/12 | 12 | 168,224 | 152,576 | 6,376 | 210.2 | 0 |
| hypogen | 11/12 | 12 | 191,112 | 116,480 | 20,294 | 485.7 | 0 |

### Judge overhead (additional)

| Judge | Input | Cached input (subset) | Output |
| --- | ---: | ---: | ---: |
| 0 | 26882 | 12928 | 847 |
| 1 | 26878 | 12928 | 875 |

Same data, model and planned one generation call do not mean equal token usage, provider cost or dollars. Input includes CLI model context; cached counts are a subset. Wall time sums per-call durations under concurrency, not end-to-end elapsed time. No actual price, billing, human labor or server-side budget was measured. Judge usage is additional. Strict CLI tests rejected common max-output configuration fields; app-server protocol exposed no verified spending or output-token cap.

## Artifacts and limitations

- `P??_native.json` and `P??_hypogen.json` contain full production packet, raw responses, output or failure, token usage and per-call elapsed time. `budget_ledger.json` hashes outputs and records every eligibility reason before judging. `judge_prompt_*.txt`, `judge_*.json`, `judge_freeze.json` and `summary.json` preserve votes and blinded assignments. No successful response was redrawn.
- The identical six-field output projection excludes extra Hypogen gap notices, which remain available in raw output. Thus model preferences are not a complete assessment of the analyst UI or human usability.
- A transparent PATH shim adds `-c project_doc_max_bytes=0` equally for both CLI arms in this nested runtime; production retains `--ignore-user-config`, sandbox and disabled tools. Python/CLI version and binary hashes are frozen; dependencies, system prompt, external backend and model weights are not fully pinned.
- This small convenience sample tests model preference, not CRPS or factual outcomes. No immediately previous Hypogen implementation or actual human reviewer was included.
