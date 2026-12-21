# Repair notes and remaining limitations

All code changes below were fixed before the experiment and are represented in the initial commit and `freeze.json`; raw model outputs and votes were not redrawn.

- Public-observation leads: `visible_proxies.collect` extracts named, numeric metric snippets solely from already-visible, date-qualified, non-synthetic HTTPS disclosure excerpts. Results retain the exact excerpt, citation and dates and are marked `visible_input_only`; neither address syntax nor the model's use of the lead verifies access, entity, period, comparability, causal effect or future disclosure. The user interface states these limitations. No model or external source lookup is added by this heuristic.
- Commercial-model review: the V18/V19 generation prompt asks who pays whom and under what terms; generated claims about charging, price changes, commissions or subscriptions are marked conditional. The UI exposes a review note. Keyword recognition does not establish whether a specific payer or price is correct and can miss other business models.
- On equal scores and diversity, the deterministic selector orders uncited candidates with fewer lexical private-data-risk cues first. This changes selection at a tied display cutoff, not the grade, and is a heuristic, not evidence that any source is public. Cited candidates are not penalized by this rule; citation is still not proof of data availability.
- Disclosed calculation operands must match their own visible cited paragraphs, not just an existing evidence ID. Matching is lexical numeric and unit equivalence only; it does not prove entity, period or metric semantics.
- Presentation separately notes calculation rounding, without changing archived calculation records or overloading the existing `approximate` flag for approximate input data. Some downstream raw legacy objects do not carry the new display note; consumers must not infer precision from the legacy flag alone.

## P05 observed after generation

Both original P05 Hypogen candidates were screened because a `profit_flip` condition began `> 0 美元時`. A proposed narrow exemption replays one candidate successfully, but independent review found it could expose existing gaps for subsequent statements such as unsupported `100件` or bare `營收為零`. A second fail-closed patch prevented those cases but also rejected supported factual values. Neither patch is included. P05 remains missing in the frozen experiment; it is not counted as a quality preference, and the guard limitation remains unresolved. Follow-up needs structured separation of conditions, claims and evidence rather than unconditional masking.

## Verification

- Integrated focused tests and budget protocol: 189 passed. `node --check research_app/web/app.js` and `git diff --check` passed.
- The complete `pytest -q tests` run started from the frozen source but ran out of temporary disk space: 4,410 passed, 124 failed, 121 errors, 9 skipped (and 89 subtests passed). Many failures/errors reported `No space left on device`. After cleaning only old, clean, already-integrated temporary worktrees and the completed run's temporary pytest files, `pytest -q --lf tests` reran all 245 failed/error test nodes: 245 passed (223 subtests passed). The full suite was not rerun end-to-end after this transient issue; do not report a single fully passing full-suite run.
- `SOURCE_SPOT_CHECK.md` is a post-blind four-case primary-source check, not a comprehensive search or a rescoring. Data not found in the inspected documents must not be described as nonexistent.
