# Fresh-event hypothesis blind pilot (after #232)

Base: `bf024bf5d3880330708a6b3a45fadff38466c51a`. Eight 2025 company announcements, one fresh Astra CLI response per method per event. Source-linked event text is a compact paraphrase, not a complete article. Freshness was checked with a limited text search in `docs/experiments` and `research`; this does not prove the events never occurred anywhere in earlier experiments or model training. Freeze protocol and inputs appear in the prior commit.

## Outcome

| Outcome | Cases |
| --- | --- |
| Two model votes favor Hypogen | 2: S01, S06 |
| Two model votes favor native Astra | 4: S02, S03, S05, S08 |
| No Hypogen card after production screening | 2: S04, S07 |
| Native Astra cards | 8/8 |
| Hypogen cards | 6/8 |

Two votes are fresh model calls, not human evaluations. The randomized orientation happened to reverse in only S01; the other five pairs had the same orientation twice. Thus the second vote is not a fully counterbalanced order test, and similar wording between judges cautions against treating them as independent evidence. Two non-outputs are reported separately from quality votes, not silently excluded or treated as quality wins. Hypogen was favored in 2 of 6 evaluable pairs, and produced a preferred card in 2 of 8 cases. This is a small exploratory result and does not establish a statistically significant difference.

## Rejected cases

* S04: a hypothetical interest-rate sensitivity of one percentage point was treated as an unsupported disclosed number. The response framed it as sensitivity rather than as a reported observation; a human should review whether rejection is appropriate.
* S07: the no-acquisition counterfactual baseline of zero dollars was treated as an unsupported amount, leaving no selected card. Zero is a model assumption in that baseline, not a claim that an observed financial figure was zero. This is a likely false rejection.

The runner preserves full model responses and production rejection reasons in the JSON files. These observations are not a fix; no code was changed in response to them during this frozen pilot.

## Budget and limitations

The two arms shared the same event packet, model, number of calls and requested response-length ceiling. This is **not a strict equal-token or equal-dollar test**: the actual prompts and output schemas differ and the word ceiling was not enforced by the API. Logged total input/output tokens for generation were 110,567 / 4,010 for native and 120,113 / 7,755 for Hypogen; input counts include shared CLI context and cached tokens. Actual prices, cache billing, latency and human costs were not measured. Judge calls are additional and not included in these generation totals. 

This comparison assesses model-judged question quality, not CRPS, realized prediction accuracy, return, or improvement over the pre-#232 system. The events are historical public information and could be present in model training. It is not prospective. The source documents and follow-up disclosures were not independently checked for whether each proposed metric is actually publicly accessible. Results are not a substitute for human review. `run.py` requires the same local CLI configuration and dependencies; its CODEX_HOME points to the experiment environment and must be configured locally before replay. No supplied model answer is relabeled as a real-world outcome.

## Verification

`PYTHONPATH=/tmp/hypogen-test-deps:. python -m pytest -q tests/test_number_ranges_regression.py tests/test_auto_questions.py tests/test_auto_select.py tests/test_contrast.py tests/test_contrast_local.py tests/test_quantity_proofs.py tests/test_competing.py`: 278 passed, one dependency deprecation warning. `python -m py_compile research/hypogen2/fresh_event_blind/run.py`: passed. The individual JSON files include exact prompts, raw responses, usage and pseudonymous session hashes; judge files include assignments and rationales.
