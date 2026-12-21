# Changes, limitations and validation

This experiment's initial commit starts from PR #236 head `a371631d472c6afbac5275483490fb0b9645b8b3`, which was open rather than merged when the experiment was performed. The unchanged old checkout and new source tree, event inputs, runner, prompt and context packets were frozen before generation; `freeze.json` and `frozen_packets.json` record the evidence. The follow-up PR targets the #236 branch and does not imply that #236 has been merged to main.

## Changes in the evaluated version

- The generation instruction no longer requires every question to express an unobservable profit threshold. It retains quantitative, falsifiable thresholds when their inputs are visible or actually obtainable, and otherwise prioritizes an observable proxy with limits explicitly stated.
- A narrow `missing_lookup_components` heuristic checks whether cost, profit, pricing or revenue terms in a main question are even mentioned in the proposed lookup. It exposes missing components in review gaps and can reorder equally scored, equally diverse candidates at a display cutoff. String matches do not prove public availability or a comparable measurement; a missing word does not prove data unavailable.
- Explicit same-entity no-event counterfactual questions receive a nonblocking reminder that the unrealized outcome is not directly observable, together with cautions about comparison groups and prior plans. Factual transaction terms or source pricing can still support quantitative questions.
- Business-model terms found in cited, non-synthetic original excerpts are displayed only as literal leads. Even a matching word does not establish who pays whom, under which terms, service or period; a free-service statement does not imply another party pays. The additional warning fields are not included in the six-field blind scoring projection.

## What was deliberately not merged

P05 from PR #236 remains an unresolved conditional zero false rejection. A prototype allowing the leading zero while matching additional source sentences passed some replay tests, but independent review reproduced false acceptance with cross-sentence denial and unsupported Chinese units (e.g. 一成 or 七箱). The prototype was removed before freeze, because a literal sentence match does not prove semantic entailment. A structured condition representation with evidence bound to individual fact spans remains a possible follow-up, not an implemented fix.

Q10 in this experiment was screened on a zero threshold and currency-scale ambiguity. `$14.6 billion` and `146 億美元` cannot be treated as equivalent solely from the bare `$` symbol without explicitly visible USD context. Neither the response nor blind results were regenerated. An independent research prototype for explicitly identified currencies was not merged or included in this benchmark.

## Validation

- Complete final evaluated source `pytest -q tests` passed **4,669 tests**, skipped 9, and passed 288 subtests (one dependency deprecation warning). A workspace-backed temporary directory avoided the prior `/tmp` space issue.
- Focused integration / protocol validation: 115 passed; `node --check research_app/web/app.js` and `git diff --check` passed.
- Both code trees and model-visible packets were checked against the freeze before and after evaluation. Event Q12 has distinct source excerpts: E1 is the unaudited FBM pro forma figure and E2 explicitly attributes it to FBM; they are not one continuous excerpt or Lowe’s own realized revenue.
- Scores, token receipts, missing-card cases and sampling / model-judge limitations are in `RESULTS.md`. The CLI did not provide a verified hard spending or token cap. Qualification limits are post hoc tests of a threshold fixed in advance, not proof of equal actual budget.
