# Frozen fresh-event V18 versus native pilot

Frozen event data: `c62801bf2a36aca6ea58a497637dbd447391f8533b0e74ed1bbe15fc70ca5094`; parent main `e2b9b4a` plus source SHA-256 snapshot in `freeze.json`. 12 issuer announcements across sectors, concise paraphrases, no actual outcomes supplied; the provided packet was unverified and identical in both arms. The model may have seen these historical events during training. Company names exclude the twenty in the immediately preceding two studies, but five have appeared elsewhere in repository material; see `dedup.json`. This is a limited search, not proof of newness.

## Outcome

Native cards: **12/12**. Hypogen cards: **11/12**. Quality votes on 11 comparable pairs: native 9, Hypogen 0, undecided 2; 1 pairs are absent and listed separately. These are two same-model preference votes on a convenience sample, not independent human judgment, verified public availability, causal benefit or realized financial forecast accuracy.

| ID | Issuer | Native card | Hypogen card | Two reversed-order judgments |
| --- | --- | --- | --- | --- |
| N01 | Braze | yes | yes | native, native → native |
| N02 | Doximity | yes | yes | native, native → native |
| N03 | Archer Aviation | yes | yes | native, native → native |
| N04 | Bimergen Energy | yes | yes | native, native → native |
| N05 | Carlyle | yes | yes | tie, tie → undecided |
| N06 | Hillenbrand | yes | yes | tie, hypogen → undecided |
| N07 | Teladoc Health | yes | yes | native, native → native |
| N08 | Nextracker | yes | yes | native, native → native |
| N09 | Trinity Capital | yes | no | not scored: a card missing |
| N10 | Laird Superfood | yes | yes | native, native → native |
| N11 | Travel + Leisure Co. | yes | yes | native, native → native |
| N12 | Celsius Holdings | yes | yes | native, native → native |

The judge prompts were mechanically checked: each pair uses identical event information, exactly reversed A/B order. Matching preferences are not proof the proposed information can actually be obtained. Disagreements or ties are undecided. Generated cards were not redrawn.

## Generation token usage

| Arm | Cards | Completed turns | Input | Cached input (subset) | Output | Sum of per-call seconds | Missing usage records |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| native | 12/12 | 12 | 164,372 | 117,504 | 6,515 | 218.2 | 0 |
| hypogen | 11/12 | 12 | 183,462 | 93,184 | 21,684 | 512.7 | 0 |

### Independent model judging overhead

| Judge | Input | Cached input (subset) | Output |
| --- | ---: | ---: | ---: |
| 0 | 24247 | 12928 | 894 |
| 1 | 24245 | 12928 | 873 |

Both arms used the same data, model and planned single generation call, but different prompts, schemas and actual token usage. **No server-enforced output-token or dollar cap was available in the CLI**, so this was not a strict equal-budget or equal-cost experiment. Cached input is a subset, not extra input; no pricing or actual billing was measured. Wall time includes local CLI overhead and summed concurrent call durations, not end-to-end elapsed time. Judge tokens above are additional.

CLI `--strict-config` rejected proposed `max_output_tokens`, `max_completion_tokens`, `model_max_output_tokens`, `model_max_tokens`, `output_token_limit` and `model_output_token_limit`; experimental app-server JSON schemas exposed no known output-token or spending cap. Context-window and compaction controls are not output caps. No claims of hard budget enforcement are made.

## Raw artifacts and limitations

- Each N?? JSON has the model-visible packet, raw model messages, selected card or failure, usage and per-call elapsed time; session IDs are hashed. `freeze.json` records source hashes and environment version. `judge_prompt_*.txt`, `judge_*.json`, `judge_freeze.json` and `summary.json` preserve independent votes and assignments.
- With the current nested environment, a transparent CLI PATH shim adds `-c project_doc_max_bytes=0` equally to both arms; the production command retains `--ignore-user-config`, sandbox and disabled tools. This changes the CLI startup configuration and should be reproduced explicitly. The CLI binary, launcher, and Python version hashes are frozen; model weights, external runtime, and Python dependencies are not fully pinned.
- The comparison projects each system output to the same six public fields; additional Hypogen gap notices are saved in its raw result but are not shown to blind judges. The quality vote is therefore not a full user-workflow or human usability test.
- The candidate set is not a prospective study, does not test CRPS, realized outcomes or generalization; absence of significant evidence must not be read as proof of no real difference. No prior Hypogen version was generated in this trial.
