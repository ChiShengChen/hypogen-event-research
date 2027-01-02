# Twelve-event follow-up: fixed-before-F07 version

This is a small, exploratory model-judged comparison. The frozen source hashes in `freeze.json` are for the implementation **before** any potential fix for the new F07 100% threshold issue. It measures preferences for the specific generated question cards, not realized predictive accuracy, value of information, CRPS, human usability, or an improvement over an earlier Hypogen version.

## Setup

Twelve historical announcement summaries, selected before any successful model output, were supplied to each arm as the identical production V18 context. The summaries are paraphrases, and the packet intentionally contains no verified source evidence; both arms see the same event text and missing-source status. Hypogen called the actual `auto_questions.attach` flow with the then-current production selector and validator; native used the same `ScenarioCodex._call` and model with a direct instruction for one structured card. Each case and arm had one completed generation call; successful responses were not redrawn. Frozen hashes cover the event file, runner and all top-level `research_app` Python files, not the CLI binary, Python libraries, system prompt, model weights, or outside environment.

Eleven pairs of completed cards were scored by two fresh `gpt-6.2-astra` judge sessions; their inputs have exactly the same events and cards with A/B exchanged for every pair. Tests verified the swap mechanically. Two model sessions are not two independent human experts; anonymity does not eliminate stylistic cues or model-specific biases. A concordant win requires both votes to choose the same method; all disagreements and ties are undecided. The paired quality comparison excludes the one missing Hypogen card, which is reported separately.

| Event | Native card | Hypogen card | Counterbalanced votes |
| --- | --- | --- | --- |
| F01 Kyndryl | yes | yes | native, native |
| F02 Instacart | yes | yes | native, native |
| F03 Viasat | yes | yes | native, native |
| F04 Xometry | yes | yes | native, native |
| F05 Hexcel | yes | yes | native, native |
| F06 Teradyne | yes | yes | native, native |
| F07 Alarm.com | yes | **no** | not evaluated |
| F08 Fiverr | yes | yes | Hypogen, native — undecided |
| F09 John Deere | yes | yes | native, native |
| F10 IDEXX | yes | yes | native, native |
| F11 Agenus | yes | yes | native, native |
| F12 CarGurus | yes | yes | native, native |

**Availability:** native 12/12, Hypogen 11/12. **Paired preference:** native 10/11, Hypogen 0/11, undecided 1/11; votes agree for 10 pairs and choose opposite methods for 1. These are same-model judgments on a nonrandom convenience sample, not factual verification or a statistically established superiority claim. The results do not support the goal of outperforming native Astra on this pilot.

F07 generated a candidate, but the production checker rejected it: its <100% vs ≥100% threshold defined whether a time interval is shorter than a year. The checker treated 100% as an unsupported quantity. This may be a false rejection of a definitional threshold. The raw response and exact rejection are retained; any subsequent fix must be evaluated separately rather than changing this frozen trial.

## Measured token usage

| Phase | Input | Cached input (subset of input) | Output |
| --- | ---: | ---: | ---: |
| Native generation, 12 calls | 164,192 | 52,224 | 6,391 |
| Hypogen generation, 12 calls | 179,292 | 61,524 | 16,272 |
| Judge 0, 1 call | 23,357 | 12,928 | 902 |
| Judge 1, 1 call | 23,357 | 12,928 | 863 |

Input counts include common CLI context. Native and Hypogen share an event packet, model and number of completed generation calls, but prompts and output schemas differ and **no hard token or dollar cap was enforced**. Input/output counts and cache accounting do not establish actual billed cost. This is not a strict equal-budget or equal-cost comparison. Judge overhead is listed separately. There were no priced API receipts, latency or human-labor measurements.

## Important limits and artifacts

- Twelve event-specific phrase searches found no exact matches in the limited repository scan, but five company names occurred in existing data; this is **not** a set of twelve unseen companies. F09 source page could not be fully opened. See `SOURCE_AUDIT.md` for source links and details.
- Historical information may be present in the model's training data. Two 2026 events have not reached the end of their one-year observation horizons as of the experiment. No ground-truth outcome study was done.
- First attempts failed before any model output due to nested `bwrap` environment permissions. They were transport failures, not model failures, and are saved in `infrastructure_attempts/`. Before retrying, a transparent PATH shim added `-c project_doc_max_bytes=0` equally for both production CLI paths; the underlying production command retained `--ignore-user-config`. The event set was unchanged, hash coverage was expanded, and inputs were re-frozen before successful generation. See `ENVIRONMENT.md`.
- `F??_native.json` and `F??_hypogen.json` contain production packet, raw model messages, outcomes and token receipts. `judge_prompt_*.txt` and `judge_*.json` contain anonymous inputs and votes; `judge_freeze.json` maps assignments and `summary.json` decodes them. Per-case claims of public availability were not independently verified.
