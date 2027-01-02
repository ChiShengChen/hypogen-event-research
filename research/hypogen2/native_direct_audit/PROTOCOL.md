# Native direct-draft audit v1 — twelve cases

## Question and present status

Does the current native, direct long brief contain enough **material, source-verifiable errors** to justify a separate targeted checker? This phase inventories errors. It does not establish that a checker is useful, compare models, or score future financial outcomes.

No case list is supplied by this package. Without a valid twelve-case manifest the study is **not started**, regardless of test success or the existence of saved fixtures. The code does not invent cases or launch a replacement provider.

## Execution boundary

1. Freeze this protocol, product code, the case manifest, selection record, and initial original-source snapshots before generation. The harness records hashes of the manifest, `PROTOCOL.md`, `briefs.py`, `adapters.py`, `codex_receipts.py`, `product_revenue.py`, `tw_open_data.py`, and `harness.py`. These checks cover those files only, not the complete dependency tree or changing remote data. It also freezes the actual requested model, configured reasoning effort, call timeout, allowlisted Codex identity settings (including token formatting), and observed CLI version/executable hash. A resumed run with changed settings is blocked **before another runtime probe or research attempt**. Unknown identity fields are rejected rather than copied, so authentication data is not recorded. New settings require a separately frozen study/output; they cannot silently replace the remainder of a batch.
2. Plain `preflight` checks the local Codex executable, version, login status, and `exec --help`. It makes **zero model calls** and can only report `ready_local_checks`. Passing those checks does not prove that provider access, quota, or the native web tool will work. `preflight --probe-native` explicitly attempts one tiny, tool-free native call whose entire final must be `{"reply":"NATIVE_PREFLIGHT_OK"}`. It may be used before a manifest exists; it never creates or counts a study case. The requested model must be explicit in `RESEARCH_CODEX_MODEL`.
3. An unavailable or unsupported native route is blocked. Do not substitute Claude, another agent, fixture responses, saved answers, or replay for native Codex/Astra. `fixture` and `replay` manifests are explicitly excluded. A model's self-reported name is not service metadata; missing observed identity or usage stays null.
4. Before any research case, `run` requires a valid complete manifest and makes its own fresh native runtime probe with scoped call receipts. A failed probe blocks the whole batch with zero research attempts. Probe attempts and any reported usage are recorded separately; a failed CLI initialization is not a completed provider answer or a study observation. A successful tool-free probe does not establish full native web support. Each research case then calls the unchanged product `research_app.briefs.write(request, adapter)`, with its direct long-form prompt, official-data readers and native web access. It does not call the product database or automatic follow-up. The initial source snapshots support auditing; they are **not** a claim that the model saw a closed, fixed evidence packet. Capture any additional primary sources needed to audit the actual answer.
5. One answered generation per case. A failed call may be tried once more **only when the receipt explicitly confirms `answer_present=false`**. An invalid answer, an interrupted call, or unknown answer presence is never redrawn automatically. A second failed call without a confirmed answer stops the run; remaining cases stay unstarted. A rerun skips terminal cases.
6. Preserve the final product answer and the schema-validated provider final when available. These are parsed JSON, not raw provider bytes. Save only allowlisted execution metadata. Never save stdout/stderr dumps, model reasoning, private debug events, authentication data, or arbitrary exception text. Output is local and ignored by git; publish only reviewed, redacted aggregates.

## Case selection, fixed before looking at outputs

- Twelve distinct issuers: three contracts/orders, three capacity/capital-expenditure events, three results/guidance events, and three financing/asset transactions. Do not select for expected checker failures.
- Exclude issuers and events already used to design the relevant pipeline or checkers; record the exclusion list and selection log. `freshness_checked` is a curator attestation, not an automated proof of freshness.
- Select the newest qualifying event per predeclared slot within fourteen days before the freeze. If necessary, expand once to twenty-eight days under the same rule. Record qualifications and any replacements before generation; never replace a case after seeing its answer.
- Each case needs an accessible primary event document and a distinct primary baseline/context document. Preserve the original document or rendered text with tables, units, periods and footnotes, its public URL, capture time, and hash. A URL or a paraphrased numeric packet alone does not satisfy the requirement.
- Use the existing full product brief. Do not shorten it to a card or demand additional length merely to elicit errors. Failed or invalid generations are reported separately, not silently dropped or replaced.

## Claim and error definitions

Separate disclosed facts, calculations, explicit assumptions/predictions, and unresolved questions. Audit factual and derived claims against **original sources and recomputed arithmetic**, not merely the model's source summaries.

A material error must (a) have a source-verifiable correction and (b) change a central mechanism, direction, important magnitude, decision threshold, or proposed verification. Record the exact claim, source location, correction, and consequence. Relevant categories include wrong metric or period, unit/currency/scale errors, double-counted costs, incorrect formulas, attributing a joint scenario to a single assumption, and calling a disclosed fact missing. Nonconsequential rounding or wording is minor. Explicit hypothetical outcomes are not errors merely because they are unobserved.

An unverifiable claim is unresolved, not automatically true or false. The gate remains null while factual claims are unaudited or unresolved. Count repeated instances of one root error within a case once; the same failure in separate cases counts separately and is also grouped by type.

## Independent review and adjudication

Two auditors independently examine every answer and original sources without seeing each other's findings or checker suggestions. **The union of their findings is adjudicated**; agreement by both is not required for a real error to count. A third adjudicator must resolve each finding as material, minor, or no error with an original source reference and rationale. Pending or unverifiable findings prevent a completed gate.

Report audited factual-claim coverage, source availability, material errors, affected cases, minor errors, unknowns, generation failures and costs. Do not report an empty audit as zero errors.

## Gate, only after twelve native answers and twelve complete audits

Let E be confirmed distinct material errors and A be affected cases.

| Condition | Decision |
|---|---|
| Missing cases, native access, original sources, successful receipts, or completed adjudication | Not started/blocked/incomplete; E, A and gate are null |
| E ≤ 2 | Stop dedicated-checker expansion; individual known defects may still be repaired |
| E ≥ 3 but A = 1 | Treat as a case-specific problem; do not proceed automatically |
| E ≥ 3 and A ≥ 2 | Eligible to design a separately frozen 16-case confirmation, provided a diagnostic can be specified without the hidden answers |

This is an operational gate, not a power calculation or evidence of superiority. The twelve cases are development/audit data and must not be pooled with the next sixteen. `summarize` compares the stored code/protocol hashes with the current files before interpreting audits. If they differ or cannot be checked, it reports `blocked_code_protocol`, preserves observed generation/failure counts, and leaves E, A and the gate null. Returning to the frozen code/protocol is required to interpret that study. A standalone blocked preflight with no case manifest has no study freeze and remains reportable as blocked native access.

The possible next study shares one new native draft between unchanged, one ordinary self-check, and one targeted-check revision. Compare targeted checking primarily with the same-call ordinary self-check, measuring material errors corrected minus introduced, and loss of correct content. Do not add rounds or samples until a favourable result appears.

## Commands and file contracts

From the repository root:

```sh
python -m research.hypogen2.native_direct_audit preflight
RESEARCH_MODE=codex python -m research.hypogen2.native_direct_audit preflight --probe-native
RESEARCH_MODE=codex python -m research.hypogen2.native_direct_audit preflight --manifest /path/to/cases.json
RESEARCH_MODE=codex python -m research.hypogen2.native_direct_audit run --manifest /path/to/cases.json
python -m research.hypogen2.native_direct_audit summarize --audits /path/to/audits.json
```

Set `RESEARCH_CODEX_MODEL` to the explicitly selected, authorized model before a native probe or run; no silent CLI-default model is accepted. Every command accepts `--output`; the default is this directory's gitignored `output/`. **Use exactly one process per output directory; concurrent preflight/run/summarize commands against the same output are unsupported.** Separate concurrent work must use separate output directories. No production database is opened. CLI diagnostics are short codes rather than raw logs. `run` without a manifest does not generate. `runtime_probes.json` retains safe probe receipts separately from case attempts.

The manifest is JSON with `schema_version: 1`, `run_kind: native_live` (or explicitly excluded `fixture`/`replay`), an ISO timestamp `frozen_at` with a timezone, and exactly twelve `cases`:

| Case field | Contract |
|---|---|
| `case_id`, `issuer` | Unique safe identifier and distinct issuer |
| `stratum` | `contract`, `capacity`, `results`, or `financing`; three each |
| `event_date`, `freshness_checked` | ISO date no later than the freeze; true after checking the exclusion list |
| `request` | Product `BriefInput`: announcement `text` and/or `url`, optional `ticker` |
| `sources` | At least two primary sources with both event and baseline roles |

Each source contains `id`, public `url`, `primary: true`, `role` (`event`, `baseline`, or audit-only `audit`), timezone-aware `captured_at`, `snapshot` relative to the manifest directory, and the file's `sha256`. Snapshots must be nonempty existing files with matching hashes; initial capture precedes the freeze. The program checks availability and integrity, not whether a curator correctly described a site as primary.

An audit JSON contains the matching `manifest_sha256` and one row per generated case in `cases`. Each row needs `case_id`, the saved `answer_sha256`, `status: complete`, `original_sources_checked: true`, positive integer `claims_total`, identical `claims_checked`, and `unverifiable_claims: 0`. It has exactly two distinct `reviewers`, each with `id`, `status: complete`, and an explicit `finding_ids` list, including an empty list when appropriate.

`adjudications` must cover the union of those lists exactly. Each decision has `finding_id`, `verdict` (`material`, `minor`, `no_error`), a third `adjudicator`, `source_id`, `source_location`, and `rationale`. Material errors also need `root_error_id` and `impact`; repeated findings with the same root id count once per case. Additional originals may be supplied in `additional_sources`, using the same source contract with snapshots relative to the audit JSON. Missing reviewers, omitted decisions, or `pending`/`unverifiable` verdicts cannot become zero errors.

The package supplies no genuine case manifest or audit judgments. Unit tests use synthetic temporary data and mock receipts solely to verify program behaviour; they never contact a provider and are not research observations.
