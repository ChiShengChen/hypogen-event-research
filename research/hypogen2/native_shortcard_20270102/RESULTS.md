# Frozen three-arm retrospective comparison

Source corpus SHA-256 `93ae21f79380133d6feddaa4a90a67ede8892ec5f23a12173bd6c9960e227f06`. Old = merged PR #237 main commit `99dc4c66c50ab52addc9b1d73c1f07c3deded0c5`; new = main at the source commit hashed at freeze; native = direct single model call. All three use the same frozen model-visible packet per event. The information consists of source title and short issuer quote(s), collected at the real UTC time recorded in `collection.json`, plus source URL and announcement date. For date-only publication timestamps, end-of-day UTC is a conservative approximation. The benchmark is retrospective, not a real-time historical forecast; training contamination is unknown. A quote or numeric lead alone does not establish downstream metric accessibility or financial causality.

## Full-sample counterbalanced preference

| Pair | Both cards | Left preferred | Right preferred | Undecided | Missing pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| new vs old | 5 | 0 | 4 | 1 | 7 |
| new vs native | 8 | 0 | 7 | 1 | 4 |
| old vs native | 8 | 1 | 4 | 3 | 4 |

Only concordant non-tie votes count as preferences. Every pair used exactly reversed positions and the same event packet; all available cards were scored even if over the qualification thresholds. Pairwise results reuse the same event and generated cards and are not independent. Two same-family model sessions are not independent human reviewers; position swapping does not eliminate model or style bias. A single stochastic output per method cannot isolate an update effect from random variation. Scores are not CRPS or realized outcomes.

## Precommitted common qualification (post hoc, not a hard cap)

Each usable card qualifies only if one completed generation call reports input ≤18,000 and output ≤2,048 tokens. This was specified before generation. Cached input is a subset of input. The CLI does not provide verified server-enforced output/token/dollar limits: calls can actually exceed the threshold, and it is not a strict equal-budget experiment. Over-limit cards, no-card and unknown-usage results remain in the ledger and full-sample comparisons.

| Pair | Both qualified | Left only qualified | Right only qualified | Neither qualified | Both-qualified left / right / undecided |
| --- | ---: | ---: | ---: | ---: | --- |
| new vs old | 2 | 4 | 4 | 2 | 0 / 1 / 1 |
| new vs native | 6 | 0 | 6 | 0 | 0 / 5 / 1 |
| old vs native | 6 | 0 | 6 | 0 | 1 / 3 / 2 |

## Case-by-case ledger

| ID | Issuer | Old qualifying / in / out | New qualifying / in / out | Native qualifying / in / out | New vs old | New vs native | Old vs native |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V01 | Owens Corning | no_usable_card / 15865 / 2010 | yes / 16211 / 1947 | yes / 14022 / 566 | missing card | native | missing card |
| V02 | FedEx | output_over_limit / 16068 / 2110 | yes / 15712 / 1297 | yes / 13869 / 551 | old | native | undecided |
| V03 | Nucor | no_usable_card / 16043 / 1320 | yes / 16043 / 1333 | yes / 13848 / 576 | missing card | native | missing card |
| V04 | Southwest Airlines | yes / 16075 / 2024 | yes / 16075 / 1883 | yes / 13880 / 513 | old | undecided | old |
| V05 | CVS Health | yes / 16237 / 1861 | yes / 16237 / 1766 | yes / 14042 / 533 | undecided | native | native |
| V06 | Hasbro | output_over_limit / 16163 / 2675 | yes / 16165 / 2042 | yes / 13972 / 540 | old | native | native |
| V07 | Mondelēz International | yes / 16153 / 1906 | output_over_limit / 16153 / 2540 | yes / 13958 / 609 | old | native | undecided |
| V08 | General Mills | yes / 16051 / 1842 | no_usable_card / 16053 / 1971 | yes / 13860 / 615 | missing card | missing card | native |
| V09 | Clorox | no_usable_card / 16053 / 2028 | output_over_limit / 16055 / 2069 | yes / 13868 / 553 | missing card | native | missing card |
| V10 | Zoetis | yes / 16245 / 1818 | no_usable_card / 16249 / 1887 | yes / 14054 / 520 | missing card | missing card | undecided |
| V11 | Marriott International | yes / 16128 / 1626 | no_usable_card / 16128 / 1729 | yes / 13933 / 529 | missing card | missing card | native |
| V12 | Verizon | no_usable_card / 16195 / 1871 | no_usable_card / 16195 / 1915 | yes / 14002 / 576 | missing card | missing card | missing card |

## Actual generation usage

| Arm | Cards | Completed turns | Input | Cached input (subset) | Output | Sum per-call seconds | Missing usage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| old | 8/12 | 12 | 193,276 | 81,408 | 23,091 | 534.0 | 0 |
| new | 8/12 | 12 | 193,276 | 81,408 | 22,379 | 520.9 | 0 |
| native | 12/12 | 12 | 167,308 | 44,032 | 6,681 | 203.0 | 0 |

## Independent judging overhead

| Pair | Direction | Input | Cached input (subset) | Output |
| --- | --- | ---: | ---: | ---: |
| new_old | 0 | 18278 | 0 | 382 |
| new_old | 1 | 18632 | 0 | 376 |
| new_native | 0 | 23322 | 0 | 624 |
| new_native | 1 | 23322 | 0 | 657 |
| old_native | 0 | 23215 | 0 | 679 |
| old_native | 1 | 23217 | 0 | 686 |

Input includes common CLI context and cached input is a subset. Sum of per-call seconds under concurrency is not end-to-end latency. There were no actual billed-dollar, human-labor or server-side budget measurements. Judge calls are additional.

## Reproducibility and limits

- `freeze.json` and `frozen_packets.json` record source hashes and exact common inputs. Any E1/E2 excerpts are individually recorded and not treated as a contiguous quotation. `visible_metric_candidates` is only a literal input clue, not independent verification, attribution or proof of public access.
- Per-arm JSON retains schema-parsed public model output, production screening and extra notices, packet, output or failure, token receipt and timing; it does not contain private reasoning or raw provider logs. `budget_ledger.json` hashes every response and registers all eligibility reasons before judges. Exact anonymized prompts, six model-judge messages and mappings are saved separately.
- Scoring uses a common six-field card; additional product/UI warning fields are retained in raw outputs but omitted from blind scoring. It is not a complete user-interface or human-review study. Three pairs each use their own two fresh judge sessions; no preselection verdict is reused as an outcome.
- The PATH shim adds `-c project_doc_max_bytes=0` uniformly in the nested environment. CLI and Python versions and binary hashes are recorded; model weights, system prompt, external service and all dependency versions are not completely pinned. A capped qualification rule does not undo tokens actually spent.
- The sample is a small historical convenience sample, not a prospective study, a CRPS study, or independent expert assessment. Use source audit and dedup notes to assess actual source and novelty limitations.

## Judge environment deviation

The original generation freeze is unchanged. Before judging, a separately published judge-stage freeze registered a different isolated configuration hash, runtime, 36 outputs and journal entries, and this ledger. Thus the judge environment deviated from the original preregistration; the six judge calls used the same specified isolated configuration path, with matching configuration hashes at the beginning and end; no per-call hash was recorded, so brief intermediate changes cannot be excluded. Both remote gates verified commit `cd2ec9a37d5fd22a360294d4ccd3f1ad14c9bc43`; all judge calls completed once, and the post-judging judge freeze check succeeded. No configuration or authentication content is retained in this report.

## Verification

- The same isolated `CODEX_HOME` was used for all generation calls. Its config hash matched the generation freeze at the start and after the last call. The config was not hashed before every call, so a transient intermediate change cannot be excluded. The temporary authentication and config copies were removed after generation.
- The judge program verified both published freezes against the same remote HEAD, and its final `assert_judge_freeze()` passed after all six calls; exit status was zero. The isolated judge authentication and config copies were removed after judging.
- All 36 generation records were checked against their attempt/result journal, case and arm identity, and frozen packet; all 36 showed exactly one completed turn. Judge attempts used a separate journal bound to the judge-stage freeze.
- Before study generation, 17 local state/protocol mock tests and 3 independent runner mock tests passed. Before judging, one deviation-wrapper mock and two independent deviation mocks passed; these tests did not call the study model.

If the entire local journal is lost, its state cannot be automatically reconstructed; unknown calls must not be redrawn.
