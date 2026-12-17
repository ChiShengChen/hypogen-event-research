# V31 | Can we avoid harmful follow-ups before paying for them?

This is a retrospective evaluation with no independent custodian. Public Company Facts downloads may start before this protocol. Publish this specification before screening either new block. V30 and all earlier data, including WHR, are development evidence only.

## Decision rule

Use V27.9's paid prefix, historical pairs, walk-forward forecasts, relevance weights, support requirement, candidate gains and best stop/rethink alternative. Keep the V30 seasonal correction fixed across paths, applied once at the end. The guard has no access to the unpurchased event field. At the second decision it may condition on the first paid signal.

For each historical pair, let b be its EPS with the current prefix, y the historical next EPS and u base sales per share. Replay today's best alternative f on this pair. If stopping, f = b. At the initial prefix, rethinking blends base net per share with the revenue estimate using the selected adoption weight. After one paid read, rethinking blends the revenue estimate with the full first proposal at that weight. A hypothetical new field proposes EPS p. Let a = (b + p)/2 or b if unavailable, which also accounts for losing a rethinking opportunity when a read fails.

Measure incremental harm h = max(0, |y − a| − |y − f|) / u. Use the weighted mean of the worst 20% by mass, splitting ties at the boundary, including zeros. Multiply by current base sales per share and 0.20. This is the contribution of the worst fifth to historical harm. It is a fixed risk penalty, not a calibrated probability, confidence bound or fitted coefficient. Use the untruncated downside alongside V27.9's original clipped expected gains. Compare rounded EPS scores at eight decimal places.

Subtract this penalty from each original gain. Re-rank fields and issuers, keeping prior ties stable. Only buy if adjusted gain exceeds read cost plus the best alternative's net gain. Otherwise take that alternative. Recompute after a successful first purchase. Leave half-adoption, current missing-answer behavior and the two-read cap unchanged. Guard off must reproduce V30.

## Population and timing

Take SEC index rows 4,001–6,000 from the same SHA-256 as V30. Exclude the first 4,000 CIKs and the V27.9 exclusion list, keep the first A–Z ticker of one to five letters per CIK. Sort ascending by SHA-256 of hypogen-v276/ plus the ten-digit CIK. Use positions 1–600 and 601–1,200 without replacing missing firms. Follow the V30 Q1/Q2 filing-date mask for all 2020–26 events, including checks for sufficient history and share changes. Require disjoint issuers. Neither future availability nor eventual loss determines eligibility. Lock both blocks' identities, histories, predictions and paths before recovering outcomes with the V30 unique subsequent 10-Q rule.

## Contrasts

Use the same historical peer pool, one required revenue observation, zero rethink cost and at most two extras per company-quarter independently.

- V30 with a 0.01 USD/share threshold is the primary control.
- V31 uses the same threshold plus the downside penalty and re-ranking.
- Veto only applies the penalty to the original top field at each prefix with no substitution.
- A fixed 0.02 threshold on V30 tests whether simply raising the price suffices.
- No extra reads still allows free rethinking.

Pool the two new blocks for the primary test. Score absolute error in next-quarter diluted EPS plus 0.01 per attempted extra under **every** policy, including the higher-threshold control. Sum absolute errors on uniquely matched rows and costs on all eligible rows (failed or unmatched attempts included). Divide by the matched count. This is an EPS-equivalent research objective, not money spent. Report V31 minus V30, negative favors V31. Use 10,000 paired company bootstrap draws with replacement, seed 31, recomputing both numerator and denominator and omitting only draws with no matches. Report the 2.5th and 97.5th percentiles and deletion of the issuer with largest absolute total difference.

Also report raw MAE and paired interval, wins/ties/losses, read counts, failures, unmatched attempts, and the largest and worst-fifth mean of positive excess absolute error over free rethinking on all matched rows. Compare both blocks separately. To isolate selection descriptively, mix the higher-read policy with the free alternative in the fraction needed to match the lower count in expectation, using a whole path or no path per row. Do not interpolate EPS. Keep all secondary comparisons and the replay of both V30 blocks separate from the primary claim. No settings will change based on new outcomes.
