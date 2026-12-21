# Changes and open limitations

- `auto_questions.rejection` distinguishes two narrowly defined assumptions from reported observations: a hypothetical sensitivity step in `profit_flip`, and a zero transaction-increment baseline in an explicit no-transaction scenario. Original #233 S04/S07 responses were replayed without regeneration and both became eligible. Unrelated observed values still require evidence.
- `question_audit` adds nonblocking review notes when a candidate explicitly compares against a symbolic operand that its lookup does not mention. The generation instruction requests comparisons whose lookup can obtain the variables needed. These checks do not prove that sources exist or eliminate all unsupported claims.
- `receipt_generation_v2` deduplicates conservative algebraic identities involving nested sums, signed addition and subtraction while preserving older inquiry replay. Nonlinear expressions are not expanded.
- `native_fallback` and `native_fallback_cli` offer an opt-in, manually orchestrated workflow: preserve a native card if the challenger is unavailable; otherwise prepare two blinded reversed-order judge requests and select the challenger only on two concordant valid preferences. This is not the app's default path, adds up to two model calls, and does not ensure a better answer. Example: `python -m research_app.native_fallback_cli start input.json`, where `input.json` contains `event_packet`, `native`, and optional `challenger` objects with the six fields `question`, `mechanism`, `rival`, `expected`, `alternative`, `check`. Save the returned envelope and send only each object in `requests` to a judge, not the private mapping; call `select` with the preserved `prepared` envelope and returned `votes` as specified by the CLI and module. Equal input information and budgets remain the caller's responsibility.

The frozen follow-up also revealed that a 100% date-ratio boundary was treated as an unsupported financial observation. It remains an open defect: a case-specific hard-coded wording was rejected as overfitting. A robust general representation of conditional and derived values, with adversarial tests, is needed. The frozen experiment intentionally retains its original rejection.

The opt-in gate was not evaluated in the 12-event generation comparison. None of these corrections establishes an improvement over native Astra; see `RESULTS.md` for the actual negative blind pilot.

## Validation

- Integrated targeted regression: 232 passed; the four newly added focused modules separately: 22 passed.
- `pytest -q tests` in the default test environment: 4,462 passed, 9 skipped, 288 subtests passed, 3 failed. The three frozen replay subprocesses override `PYTHONPATH` and could not import `pytest` in that environment.
- Reran those exact three failing node IDs in a separate venv whose site path included the test dependencies: 3 passed. The entire suite was not rerun in that venv; the initial full-suite failures remain recorded.
- Unscoped `pytest -q` also encountered five collection errors in historical research/doc experiments involving module-name and path collisions; this was not a passing full-repository test.
