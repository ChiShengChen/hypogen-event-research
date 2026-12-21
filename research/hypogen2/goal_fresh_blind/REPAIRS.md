# Repairs and experimental boundary

The first commit freezes the modified V18 code and fresh-event dataset used in `RESULTS.md`. The later changes described below were developed **after** all responses and blind votes were frozen; they were not evaluated in that comparison. The prior and current studies used different events, so neither the change in win count nor these repairs establishes an improvement over the previous version.

## In the blind-test version

- A narrowly constrained conditional duration ratio allows a definitional 100% threshold for matching, complementary date-ratio bounds. The frozen F07 response from the previous study replays without regeneration and is selected; no claim of real-world public availability follows. The implementation was subsequently hardened after independent review found omitted event words could alter meaning.
- Public-check prompt and UI distinguish a planned lookup from verified public availability. A nonblocking audit marks possible needs for private client, contract, and counterfactual information. No external source retrieval or verification is implied.
- Counterfactual guidance differentiates an incremental total from substitution or diverted activity, asks for comparable populations and cautions that before-after changes do not establish causality. A nonblocking audit flags explicit displacement rivals.
- Calibration removes discarded duplicate cases without letting them suppress a later otherwise-eligible observation; source/metric deduplication does not establish statistical independence.

## Additional changes after the blind evaluation

- Harden duration endpoint matching against words such as cancellation and postponement, with adversarial tests; free-text semantics remain an open problem.
- Separate observed zero values from conditional zero thresholds in the V18 numeric rejection path, preserving evidenced values and narrow explicitly stated assumptions. Avoid carrying assumptions across adversative clauses.
- Compare fraction values exactly: for example 1/3% is not 0.33%. This conservative choice changes one Costco fixture from 4 eligible cards to 3 because the stored evidence has only rounded -7.69%, not an exact derivation of -100/13%; approximate or derived values require future structured provenance.
- Check a narrow class of explicit Chinese revenue growth/decline and profit/loss direction contradictions. The screen requests human review and does not establish general entailment, cross-entity identity or temporal equivalence.
- Parse a conservative subset of Chinese percentages and amounts, including 零%, 零點五%, 百分之十, negative values and mixed ranges; ambiguous spelling is rejected. Expressions such as 五成, 十分之一, and large Chinese numeral units are not supported.
- Reject invalid fraction and invalid Chinese-number markers even if the same malformed expression is present in both evidence and candidate.
- Preserve explicit factual-transition detection after a semicolon in the narrow direction-conflict check; conditional clauses remain conditional and labeled time periods are not assumed equivalent.
- Supply research screening now also distinguishes observed zero values from explicit hypothetical zero comparisons in falsifier text; other free-text ambiguity remains.

Unit labels such as 百萬美元 and symbolic amounts such as 325×g 億歐元 are preserved, and narrow per-unit sensitivity statements are kept distinct from observed amounts. Supply research screening and general free-text claims should not be considered semantically verified by these rules. Screens can still reject correct candidates or miss contradictions. Follow-up validation is required.

## Validation and compatibility

- A complete `pytest -q tests` run initiated from the frozen blind-test implementation passed 4,499 tests, with 9 skipped and 288 subtests passed. Additional source changes occurred while it ran; it is not a full test of a single immutable version.
- A later complete run, after additional numeric changes but before the last compatibility corrections, had 4,609 passed, 4 failed, 9 skipped, and 288 subtests passed. The failures concerned original v20 translation, original hypothesis review, V19 industry replay, and V21 replay. During this run further code changes occurred; do not treat it as a test of a single frozen final tree.
- The four exact failing tests all passed on the final code after fixing Arabic million-unit handling, symbolic unit labels and per-unit conditional sensitivity. Final integrated focused coverage, including all four replay cases, passed 330 tests. The entire suite was not rerun after these last corrections.
- `node --check research_app/web/app.js` and `git diff --check` passed. Historical on-disk results were not regenerated. The `test_industry.py` regression explicitly checks that one Costco candidate is removed under exact rational evidence matching while preserving other archived outcomes.
