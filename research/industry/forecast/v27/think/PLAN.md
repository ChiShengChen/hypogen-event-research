# V27.9 | When to rethink an estimate and when to buy another observation

Protocol locked before any outcome extraction. This is historical SEC replay on public, date-masked filings. It is neither prospective nor independently blinded. V27.8 and all earlier results are development data.

## Two held-out company slates

Keep the V27.6 ticker index digest and exclusions. Exclude every CIK appearing in the first 2,000 index records, take rows 2,001–4,000, retain the first eligible ticker per CIK and sort by the same salted hash. Allocate ranks 1–480 to Q1 → Q2 2026 (primary) and 481–960 to Q2 → Q3 2026 (replication). Verify no overlaps with any of the four previous slates. Reuse V27.8 filing cutoffs, input masking, first 100 eligible or end of slate, shared 20-issuer historical reference pool, matching rules and no backfill. Publish the masked data and decision paths before extracting actuals.

## Available actions

Read revenue once per issuer, then allow at most two new fields per issuer, sharing a cap of N extra reads where N is the number selected. Also examine floor(N/2). A failed read costs one, leaves the estimate unchanged and closes the issuer. Close after two extra reads. At each open prefix the issuer can choose among the following actions.

- Stop and keep the current estimate. Its incremental gain and cost are zero.
- Rethink once, then close. Reuse only the last paid proposal and its pre-update estimate. With only revenue, change its weight from 100% to 75% or 50% against the seasonal baseline. After one successful extra, change the weight of that proposal from 50% to 25% or 75% against the revenue estimate. No new observation. Do not propose an update when the underlying estimate is invalid or unchanged.
- Ask for the best still-supported field as in V27.8. Apply half the change, then reconsider if eligible.

For both rethink and ask, use the V27.8 historical prefix, observed-signal similarity, peer weights, per-row normalized gain clipping and minimum support of three. Compare projected absolute-error reduction in EPS units minus action cost. Use the best strictly positive rethink net gain or zero as the fallback. Rank asks globally by net gain minus this fallback. Only pay if that surplus is strictly positive and a slot remains. Ties prefer stopping, then rethinking, then asking. Resolve ties within a rethink menu by listed weight order and across issuers by CIK. Leave V27.8 field order unchanged. At the cutoff apply the best fallback separately to each remaining issuer, even at zero budget. This is a myopic allocation rule with an explicit opportunity cost.

## Scoring and controls

Primary loss is the matched mean absolute EPS error plus (ask price × all extra attempts + rethink price × executed rethink actions) / N. Mandatory revenue is common to all arms. Prices are assumed EPS error equivalents. Use (0.01, 0) as primary and (0, 0), (0.02, 0), (0.01, 0.002) for sensitivity. No tuning on either panel.

The primary comparison is the three-action rule minus V27.8 adaptive at N, using primary prices on the first panel. Repeat separately in the second panel. Report raw MAE, paid attempts, rethink counts, and differences with 10,000 paired issuer bootstrap draws, V26 seed and percentile intervals keeping decisions and cost differences fixed. Report the largest absolute contributor and the estimate without that contributor.

Descriptive controls include revenue only, rethink on revenue without further reads, rethink only after the first extra, V27.8 with terminal rethink added but no opportunity cost in allocation, and V27.8 with the same number of paid checks as the joint rule if feasible. Freeze the alternative paths separately. At each successful first extra on the primary joint path, also compare immediate EPS error of the chosen field and the runner-up from the same issuer's initial menu when available. Score failed runner-up reads at the unchanged estimate. This counterfactual is never fed back into the policy. Report same-path effects of terminal rethinking by prefix. Avoid counting repeated states as independent issuers.
