# Frozen hypothesis replay source

`hypothesis-v12-source.zip` contains the 17 unmodified Python source files needed
by the published E1/E5/E6 replay manifests. The bytes come from Git commit
`442860ffc899404679d5095ca810815c7149aab6` using `git show COMMIT:PATH`.
The ZIP uses fixed metadata so it can be reproduced deterministically.

Every source file was verified against the SHA256 recorded in the existing
archives, which remain unchanged:

- `docs/experiments/hypothesis-improvement/e1-pilot/e1-replay.zip`:
  `manifest.json` → `code_sha256`.
- `docs/experiments/hypothesis-improvement/e5-confirmation/e5-replay.zip`:
  `manifest.json` → `code_sha256` and `e5_code_sha256`.
- `docs/experiments/hypothesis-improvement/e6-comparison/e6-replay.zip`:
  `manifest.json` and `main-hypotheses/manifest.json` → `code_sha256`.

The three published-source regression tests use `frozen_hypothesis_replay.py`
when the working source no longer matches those manifests. The helper checks
the complete inventory and every file hash, copies the source packages and
read-only reference data into a temporary directory, and overlays the verified
snapshot. A separate Python process then runs the same selected pytest test and
its original assertions. An explicit recursion guard fails if the child still
has a source mismatch. The benchmark loaders and their hash checks run normally.

This is an offline replay of existing receipts: it does not fetch Git history,
invoke a live model, rewrite published manifests or results, skip tests, or claim
that the current application is the historical implementation. The remaining
tests, including the cross-field shortlist tests, execute the current source.
Bundling the small source archive makes this work in shallow checkouts without
network access.
