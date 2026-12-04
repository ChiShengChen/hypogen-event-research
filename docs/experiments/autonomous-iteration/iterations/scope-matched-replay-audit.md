# Scope-matched new-cohort replay audit and publication boundary

2026-12-04. Read main 55349cbc9ae5c6cb7b32e27702e79de9810b6d7b and PR #29 head f4e729e3483665d44444d78c2acbddab78b1b8e8; PR #27 merged, #26/#28 open. Continue existing branch, not a new experiment. No new model or source acquisition, no rerun of O496, no new cases.

## Private readback and independently recomputed arithmetic

Restored both replay archives from private Library. CRC, unique member names, manifest inventory and all payload SHA-256 checks passed (74 + 49 = 123 payloads). Archive digests:

- 721: 7a8ee3c53352a82df9bc97dfdb057ba9d51078619c4cc2ded5e6f905d060ba12 (1,559,528 bytes).
- 730: 03135bde8f99e9288c104f220371c8f4b464d5eef04714e5362e8e57435c679e (2,724,488 bytes).

Using a separate local calculation from archived ratings/maps, not executing archived code, reproduced scope pilot old/new Q 65/72 in both reviews and D 45/48, 44/48 (sums). New six-case direct/augmented scores:

| Review | Direct Q | Aug Q | Delta Q /12 | Direct D | Aug D | Delta D /8 | Delta goal /2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 61/72 | 67/72 | +1 | 43/48 | 44/48 | +1/6 | +1/6 |
| 2 | 63/72 | 67/72 | +2/3 | 45/48 | 44/48 | -1/6 | -1/6 |

Verified byte-identical augmented policy text between the exposed scope pilot and new-six treatment (SHA-256 6eec719cda7ef5eda0a3c9ecebb89148a86c70eccd71179b993ae307b75f3a1f), equal tasks/cases/menus across new arms, empty direct policy, all six filing text receipt hashes, all 12 action excerpt hashes/lengths/menu membership, and identical key/reference-review labels. Both arms: initial 6/18, final 18/18; semantic pass flags 18/18, R@2=6/6, one primary-file check per case, false exclusion 0/6, true exclusion recall 6/6, paired corrections/regressions 0 for final status. These are archived judgments, not a new independent fact review. Q meets both-review thresholds; D and strict R fail; goal delta changes sign. No stratification, native production validator, independent adjudication or provider telemetry established. Do not call this a formal pass or count reused sessions as independently verified worker starts. Keep historical complete-intervention count five pending native budget/guard reconciliation. Confirmation attempts remain zero.

## Publication boundary incident

Repository visibility is public. The two raw ZIPs added at the reviewed PR head have Git blob SHA-1 values exactly equal to the restored private archive bytes (109e684c16d02ef6b32fb4c99c4fd9ea7135467f; 4dec3236cb922185373592fa386519360e2b2919). They contain raw packets, responses and ratings/maps, not just public method. Under the standing private-only rule this commit removes both ZIP entries from the proposed tip; the private originals have been recovered. Prior Git objects/PR history may remain accessible; this is not a history purge and does not establish that no one accessed them. No force update, repository visibility change, or history rewrite authorized/performed. Do not merge this PR history into main; a clean publication path and repository-owner remediation are needed. Preserve prior experimental results, not raw public copies.

## Next design (proposal only; not a frozen trial)

The new-six study's single filing per case suffices for all status targets, so R is saturated even though the 90-day economic prediction is not tested. Before choosing any next source or opening outputs, preregister a non-overlapping issuer/event-family frame and source availability rules; require genuinely later dated outcome evidence for prospective claims, distinguish event time from disclosure time, and use input-defined strata (two each) with identical allowable check budgets and menu visibility across arms. Freeze target ordering independently of labels, target applicability, exact outcome horizon, permitted source window, primary vs later document roles, missing/unavailable treatment and source receipts before generation. Do not select according to observed model failures or make a hard task artificially unreachable. No new private dispatch authorized by the single-case grant. Independent source adjudication, complete native comparison protocol and authorization remain blocking. Git DNS failed in this environment; only connector reads/commits and offline replay audit available, no new CI or integration claims. Pause pending remediation and scope readiness.

## Owner-authorized publication of the two replay archives

The owner explicitly requested the complete two ZIPs on GitHub. This supersedes the preceding removal and merge-hold recommendation for these exact archives. Both original blobs are restored under `benchmarks/replays/`. Other archives and future private transfers remain separately scoped. Experimental findings and confirmation criteria are unchanged.
