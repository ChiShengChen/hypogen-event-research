# Iteration 0001 — P3-01a: archival source-scope boundary (2026-12-03 Asia/Taipei)

Status: partial preparation; blocked before the live comparison. No quality result, no production change, no formal confirmation attempt.

## Identified failure

E3 mechanical score checks reference status and required evidence IDs. A reason can still assert that regulatory approval is closing, or that missing disclosure proves a negative economic result. E3 also exposes action available_at values in its raw view, and Replay.wait advances to the actual next release, creating a potential hindsight cue. These are measurement and input-integrity problems, not evidence that either arm is better.

## Implemented boundary

- Opt-in standard-library module benchmarks/p3_source_scope.py. Does not change existing E3 or production.
- Source receipt ties retrieved excerpt, HTTPS URL, locator, publication-day availability proxy and retrieval-recording time to a content hash. Whole-document bytes were not obtained; document_sha256 remains null. Publication-day proxy is not a historic archive capture.
- Receipt enrichment matches the visible evidence delta. No new evidence from wait, duplicate or unavailable actions.
- public_view removes per-action actual availability metadata. A planned wait date must be grounded in the initial public record and supplied equally to both arms. validate_wait rejects a different hindsight-selected date. This is a guard, not a replacement executor. Action texts must also be checked for answer leakage before use.
- review_packet binds the actual delivered conclusion and reason to the fixed claim and all visible receipts; reviewed_resolution_at_2 requires both E3 mechanical correctness and the three supplied semantic judgments (scope match, status justified, reason faithful). Missing judgment stays NA, not a zero or a successful case. Independent truth is explicitly not asserted. A caller must bind mechanical score and review packet to the same accepted output, verify review provenance and account for invalid/missing outputs.
- Clean direct Astra prompt contains no VOC estimates. It is a prompt component only; the shared output schema and full paired execution have not been wired or tested.

Define for claim i: r_i = m_i AND s_i AND j_i AND f_i, where m is E3 mechanical correctness, s is reviewed scope match, j is reviewed status justification, f is reviewed reason fidelity. Case reviewed resolution = AND over all assigned claims only if all are reviewed; otherwise NA. This is a project gate, not a calibrated probability or verified ground truth.

## Archival development inputs

Two newly prepared development cases, four fixed claims, five excerpts from real dated issuer releases, covering current status vs financial consequence, announced vs actual, a preannounced expected date, and bounded-archive unavailable checks. Cases are from the same transaction event family, and are not independent confirmation samples. Original questions, claims, case-to-source mapping, expected conclusions, excerpts, and provenance records are excluded from public Git. Source text was inspected in this run; independent adjudication is pending. No actual agent action was dispatched. In this setting unavailable means no receipt in the bounded archive, not proven absence of all public data.

Private packet SHA-256: 096f1c67a28fbbbfeed8629465f665f39e06c945bbfe082b9bbd82c59b65e2f4.
Local ZIP SHA-256: bd818eb9c5dc8e44a3d4266bc7f21230bc04fa56b0b7b487b9585fd701a1dd5a.
ZIP CRC check and packet hash verified locally. Two private Library upload attempts (JSON and ZIP) returned AccessDeny at attachment-for-retrieval; durable private storage not verified. Do not run a new comparison using a guessed recreation. Retrieve and hash-verify the user-delivered ZIP or seal a transparently new development packet if authorized.

## Validation

15/15 new boundary unit tests passed in an isolated directory, Python standard library; these are synthetic unit tests, not live model scores. Command: python -m unittest discover -s tests -v (directory contains only the new test module). Local Git blob IDs: module 44043cfd194dd691e35bb7132d6d78f0786bbba8; tests 6a45ef398f329c8f546d4232122a53c94f11e2d3. Full checkout unavailable: git remote access failed DNS resolution; no Codex CLI found. Existing E3 was read through GitHub, but its real runner and full test suite were not executed here. Separate content review and full integration checks remain pending. No CI results claimed.

## Result and next gate

New model workers 0, model calls/tokens/cost/latency/snapshot null, check/wait actions 0, evaluated paired cases 0. Q, D, E/F/U, semantic R@2, and Hypogen-minus-Astra differences are unmeasured. Formal acceptance not passed; no promotion.

P3-01b: recover verified private archive; obtain a working repo checkout and actual Astra inference path using existing authorization; run E3 integration tests and separate content review before merging. Freeze the paired protocol before inference: same neutral action choices, evidence, public dates, output schema, resource limits, and two action cap; use separately generated direct-Astra outputs without Hypogen/VOC directives. The candidate intervention, retry accounting, blind semantic source adjudication, and actual telemetry must be finalized before outputs. Do not use a check that merely assumes the outcome. Deliver the useful next action in the user-visible output. If six turn-workers are used for two arms, at most two remaining workers including retries and review; no cross-round reset. No new paid API resource is authorized. Independent source truth is needed before formal confirmation. Stop/hold the pilot while the execution and archive prerequisites are unavailable.
