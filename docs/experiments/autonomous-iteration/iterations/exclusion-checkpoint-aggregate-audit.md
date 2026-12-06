# Exclusion checkpoint: aggregate audit and source-frame reproduction

2026-12-04. Review of PR #29 at f3ab9285160b4b725c674609395662035d3e58dd, based on main 55349cbc9ae5c6cb7b32e27702e79de9810b6d7b; PR #27 is merged, #26 and #28 are retained as open draft work. This is a zero-new-model follow-up; it does not rerun any case, infer unobserved telemetry, or authorize transmission of further private inputs.

## Actually reproduced locally

Two existing private source ZIPs were recovered and CRC-tested (1,034 + 26 members, including non-payload members). The preflight-order archive SHA-256 is d09f0369cf0a70865fe389eec8c808b060743ef9f4f3aea6691d3fc81248e9ae; the pre-source-plan archive SHA-256 is cf2932972e7bb55cb6531d4a85637187809f04cf3e411e0a2897f09c937c141a. No newly created private archive was required for this aggregate-only audit.

Read the original index and effective exclusion manifest in the first archive. Check exact 8-K, date window, numeric CIK, EDGAR path prefix and unique filing paths; sort by filing date then filing path (equivalent to constant-prefix source URL). The original 30,623,993-byte index SHA-256 is 0a35b8959382710f3c894bdcc10bc4707cd6f466f04c851c7f93aa8de0b0850f, 16,723 exact 8-Ks. Slice zero-based [720:960]; join paths with newline and no final newline. The frame hash is 7a0627f0a5b63cec4a6536f70e3aa8e93dec61b0094be7780366fb7c74fbb673. Exclude ten-digit CIKs in the first 720 rows or the effective manifest (SHA-256 4f71c2dfc2633d4e6bef4b68f61255a332a6086a9d7eebf1b8492ccdecf68d9a). Reproduced 240 rows, 43 excluded, 197 remaining, 193 unique remaining issuers. This verifies the metadata arithmetic, not event/secondary-party exposure, source order or six-case admission. No new filings were opened.

## Audit of existing reported experiments (not new inference or raw-response replay)

| Checkpoint | Old Hypogen | New Hypogen | Direct Astra | Decision |
| --- | ---: | ---: | ---: | --- |
| Exposed single-case final status | 3/4 | 4/4 | 3/4 | +1/4 status accuracy; reduced schema and fixed old path |
| Single-case unresolved false exclusion | 1/2 | 0/2 | 1/2 | -1/2; one reported correction |
| Single-case true exclusion recall | 1/1 | 1/1 | 1/1 | unchanged; zero reported regressions |
| Six-case status-only unresolved false exclusion | 0/6 | 0/6 | 0/6 | inconclusive, strict improvement absent |
| Six-case status-only true exclusion recall | 6/6 | 6/6 | 6/6 | unchanged |
| Six-case status-only total | 18/18 | 18/18 | 18/18 | zero paired corrections/regressions as reported |

The exposed single-case counts agree with the user's reported result and PR #29. The reduced output schema differs from the historical full-schema control; neither the result nor the status-only six-case pilot is the preregistered full-path regression or a valid independent comparison. Six-case status pilot had no evidence selection or hypothesis generation. Its label key hash is reported, but the raw key, responses, receipts, target mappings, complete worker ledger and separate source review were not found in the available conversation uploads or recent private-library listing. Do not reconstruct them from aggregates. The six cases have already been exposed to all three arms; never reuse them as fresh validation or confirmation.

Recomputed the generation pilot means from the reported totals (six cases per review):

| Review | delta Q /12 | delta D /8 | Q >= 0.5 | D >= 0.5 |
| --- | ---: | ---: | --- | --- |
| 1 | 2/6 = 0.3333 | 4/6 = 0.6667 | no | yes |
| 2 | 2/6 = 0.3333 | 2/6 = 0.3333 | no | no |
| Mean | 0.3333 | 0.5000 | no | not both |

R@2, E/F/U/goal and other required guard values are not available as a complete native evaluation; no formal result. A mean depth of 0.5 does not satisfy both-review requirement. This is an exploratory prompt comparison on already exposed cases, not an additional complete intervention for the existing counter. The full non-improvement count remains five; no confirmation attempt is opened.

## Blocked and resume conditions

Direct Git network DNS failed in this execution; connector reads plus local archived-index computation were available. No CI check runs or submitted review were present on the reviewed PR #29 head. Separate content review and private replay persistence for these latest reported pilots are not established; do not merge on this audit alone. Source identities, within-filing acquisition order, task/evidence eligibility and independent source adjudication remain unresolved. The user authorized private input transmission only for the previously completed single case; no new private model dispatch is authorized here. Preserve the reported results and do not rerun that case or replace the six-case zero-error result. Pause after documenting the blocker.

Next: recover and reconcile the actual private receipts, labels, prompts and outputs, source/exposure ledger and stage budgets for the reported work. Then assess the full matched-schema new-vs-old gate using genuinely unexposed development cases and a prospectively fixed source selection protocol, only with appropriate execution/transfer authorization. The existing status-only zero-error comparison does not permit moving directly to the stronger Astra gate. No new cases admitted in this audit; no scores generated; provider calls/tokens/cost/latency/snapshot for historical work remain null. Production remains unchanged; confirmation_ready=false; scoped_success=false.
