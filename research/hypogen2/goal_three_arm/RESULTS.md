# Frozen three-arm retrospective comparison

Source corpus SHA-256 `a54e296583afd2ec7ce363e571b0eacc8c770a0a8280a79c6017cd15c829ac40`. Old = unmerged PR #236 head `a371631d472c6afbac5275483490fb0b9645b8b3`; new = updated source tree hashed at freeze; native = direct single model call. All three use the same frozen model-visible packet per event. The information consists of source title and short issuer quote(s), collected at the real UTC time recorded in `collection.json`, plus source URL and announcement date. For date-only publication timestamps, end-of-day UTC is a conservative approximation. The benchmark is retrospective, not a real-time historical forecast; training contamination is unknown. A quote or numeric lead alone does not establish downstream metric accessibility or financial causality.

## Full-sample counterbalanced preference

| Pair | Both cards | Left preferred | Right preferred | Undecided | Missing pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| new vs old | 7 | 4 | 2 | 1 | 5 |
| new vs native | 11 | 3 | 6 | 2 | 1 |
| old vs native | 8 | 2 | 5 | 1 | 4 |

Only concordant non-tie votes count as preferences. Every pair used exactly reversed positions and the same event packet; all available cards were scored even if over the qualification thresholds. Pairwise results reuse the same event and generated cards and are not independent. Two same-family model sessions are not independent human reviewers; position swapping does not eliminate model or style bias. A single stochastic output per method cannot isolate an update effect from random variation. Scores are not CRPS or realized outcomes.

## Precommitted common qualification (post hoc, not a hard cap)

Each usable card qualifies only if one completed generation call reports input ≤18,000 and output ≤2,048 tokens. This was specified before generation. Cached input is a subset of input. The CLI does not provide verified server-enforced output/token/dollar limits: calls can actually exceed the threshold, and it is not a strict equal-budget experiment. Over-limit cards, no-card and unknown-usage results remain in the ledger and full-sample comparisons.

| Pair | Both qualified | Left only qualified | Right only qualified | Neither qualified | Both-qualified left / right / undecided |
| --- | ---: | ---: | ---: | ---: | --- |
| new vs old | 2 | 8 | 0 | 2 | 2 / 0 / 0 |
| new vs native | 10 | 0 | 2 | 0 | 3 / 5 / 2 |
| old vs native | 2 | 0 | 10 | 0 | 1 / 1 / 0 |

## Case-by-case ledger

| ID | Issuer | Old qualifying / in / out | New qualifying / in / out | Native qualifying / in / out | New vs old | New vs native | Old vs native |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | GXO Logistics | no_usable_card / 17211 / 1861 | yes / 17494 / 1812 | yes / 15303 / 558 | missing card | native | missing card |
| Q02 | Alnylam Pharmaceuticals | no_usable_card / 17239 / 1500 | yes / 16006 / 1162 | yes / 13817 / 546 | missing card | new | missing card |
| Q03 | Crocs | no_usable_card / 15740 / 1257 | yes / 16025 / 1977 | yes / 13834 / 532 | missing card | native | missing card |
| Q04 | Datadog | output_over_limit / 15713 / 2063 | yes / 15998 / 2022 | yes / 13807 / 509 | undecided | native | native |
| Q05 | Kimberly-Clark | output_over_limit / 15721 / 2219 | yes / 16008 / 1935 | yes / 13815 / 568 | old | native | undecided |
| Q06 | WM | output_over_limit / 15713 / 2202 | yes / 15998 / 2007 | yes / 13807 / 544 | new | native | native |
| Q07 | AGCO | yes / 15731 / 2043 | yes / 16018 / 1388 | yes / 13821 / 528 | new | undecided | old |
| Q08 | Duolingo | yes / 15706 / 1412 | yes / 15983 / 1228 | yes / 13798 / 598 | new | undecided | native |
| Q09 | Hims & Hers | no_usable_card / 15730 / 1430 | yes / 16013 / 1207 | yes / 13822 / 531 | missing card | new | missing card |
| Q10 | Johnson & Johnson | output_over_limit / 15738 / 2305 | no_usable_card / 16021 / 1920 | yes / 13830 / 637 | missing card | missing card | native |
| Q11 | Shutterstock | output_over_limit / 15709 / 2053 | yes / 15994 / 1926 | yes / 13805 / 525 | old | new | old |
| Q12 | Lowe's | output_over_limit / 16096 / 2177 | output_over_limit / 16381 / 2085 | yes / 14186 / 660 | new | native | native |

## Actual generation usage

| Arm | Cards | Completed turns | Input | Cached input (subset) | Output | Sum per-call seconds | Missing usage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| old | 8/12 | 12 | 192,047 | 142,720 | 22,522 | 525.1 | 0 |
| new | 11/12 | 12 | 193,939 | 142,720 | 20,669 | 494.4 | 0 |
| native | 12/12 | 12 | 167,645 | 141,568 | 6,736 | 225.0 | 0 |

## Independent judging overhead

| Pair | Direction | Input | Cached input (subset) | Output |
| --- | --- | ---: | ---: | ---: |
| new_old | 0 | 21590 | 12928 | 539 |
| new_old | 1 | 21586 | 12928 | 583 |
| new_native | 0 | 27179 | 12928 | 861 |
| new_native | 1 | 27183 | 12928 | 916 |
| old_native | 0 | 24087 | 0 | 709 |
| old_native | 1 | 24087 | 12928 | 708 |

Input includes common CLI context and cached input is a subset. Sum of per-call seconds under concurrency is not end-to-end latency. There were no actual billed-dollar, human-labor or server-side budget measurements. Judge calls are additional.

## Reproducibility and limits

- `freeze.json` and `frozen_packets.json` record source hashes and exact common inputs. Q12 contains two separate excerpts: E1 is the unaudited pro forma footnote; E2 attributes the amount to acquired FBM. They are not one contiguous quotation. `visible_metric_candidates` is only a literal input clue, not independent verification, attribution or proof of public access.
- Raw per-arm JSON retains full model responses, production screening and extra notices, packet, output or failure, token receipt and timing. `budget_ledger.json` hashes every response and registers all eligibility reasons before judges. Exact anonymized prompts, six model-judge messages and mappings are saved separately.
- Scoring uses a common six-field card; additional product/UI warning fields are retained in raw outputs but omitted from blind scoring. It is not a complete user-interface or human-review study. Three pairs each use their own two fresh judge sessions; no preselection verdict is reused as an outcome.
- The PATH shim adds `-c project_doc_max_bytes=0` uniformly in the nested environment. CLI and Python versions and binary hashes are recorded; model weights, system prompt, external service and all dependency versions are not completely pinned. A capped qualification rule does not undo tokens actually spent.
- The sample is a small historical convenience sample, not a prospective study, a CRPS study, or independent expert assessment. Use source audit and dedup notes to assess actual source and novelty limitations.
