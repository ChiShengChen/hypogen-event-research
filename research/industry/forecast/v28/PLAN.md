# V28 | Does the prior-year quarter make a comparable starting point?

This protocol precedes V28 screening, forecasts and scoring. The idea comes from the V27.9 CNC audit. All previously scored issuer–periods, including CNC in Q3 2026, are development examples. The primary test uses another period from an existing slate. No third party holds out the answers. These are historical filings, with survival and reporting filters, accessible to the researcher.

## Fixed samples

Use the archived Company Facts bytes and SHA-256 records from four complete, mutually disjoint 480-CIK slates. Keep the original order and unavailable records. Reapply the V27.8 screen to the whole slate for each window, stopping after 100 eligible issuers. Use only filings through the window cutoff and then through the event filing. Keep the same quarterly ranges, minimum three completed historical pairs, share review, reference pool and unique subsequent matching rules. Missing outcomes stay missing. No replacements.

| Panel | Original V27 slate | Event → target | Filing cutoff |
|---|---|---|---|
| primary | think/fresh | 2026 Q2 → Q3 | 2026-08-31 |
| rotation1 | stopping/temporal | 2026 Q1 → Q2 | 2026-05-31 |
| rotation2 | think/temporal | 2026 Q1 → Q2 | 2026-05-31 |

These three issuer–target pairs of slates were not scored by V27.8–9. Some targets were event inputs in those studies. Report each panel separately. As a secondary historical stress test use both 2025 Q1 → Q2 and Q2 → Q3 on **all four** slates (including stopping/fresh), with the same month and day cutoffs one year earlier. Summarize these eight batches together, clustering by CIK. These earlier periods can overlap past training data. Run the V27.9 three original panels only as separate development checks. Do not pool any development cases into the tests.

## Intervention fixed before scoring

Replay V27.9 with N extra slots, ask price 0.01, rethink price 0 and one initial revenue read per issuer. Keep every question, failure, model weight and terminal action unchanged. Only after this path closes add a signed seasonal net-income correction per diluted share. This isolates the value of changing the level carried forward and leaves the gross profit, opex and tax responses as originally forecast. Keep the reported total diluted EPS target. Never edit a filing or replace a target with continuing operations.

For last year's corresponding quarter, let m be net income divided by revenue. From the eight most recent other quarters ending before the event and filed strictly before its filing, compute median M of net margins and median absolute deviation MAD. Require at least four. Use radius R = max(0.03, 4.4478 × MAD). The statistical correction is [clip(m, M − R, M + R) − m] × base revenue / base diluted shares. No adjustment inside the band.

**Primary intervention** requires both a margin outlier and a matching signed item in that exact base 10-Q. Use only unique single-quarter facts with the same start as diluted EPS, end, filing date, fiscal quarter and accession. Discontinued operations EPS is a signed after-tax component. Treat positive impairment charges (goodwill, assets, long-lived assets held for use, or intangibles excluding goodwill) as negative income and signed business or asset disposition gains as positive income. Convert these dollar amounts to EPS with the existing 0.79 scenario multiplier and base shares. Use a materiality floor of 1% of base sales. For opposite material signs or a disagreement with the outlier direction, abstain. Otherwise cap the statistical correction at the largest absolute matching impact. Never sum overlapping tags. This is a sensitivity scenario, not a reconstruction of audited earnings or a classification of recurring income. Preserve a separate statistical-only control, the unmodified V27.9 estimate and the simple revenue-only forecast.

## Checks and scoring

Freeze the masked inputs, source links, decision paths, all estimates and protocol hash before recovering subsequent-quarter results. Report absolute error in USD/share, the primary difference versus V27.9, the statistical-only difference versus V27.9, and their head-to-head difference. Negative favors the first arm. Report paired 95% percentile intervals with 10,000 issuer resamples and seed 26, win/loss/tie counts, number corrected, missing labels and largest-contributor deletion. A degenerate all-tie interval is uninformative. The same event-read costs cancel within the matched-path comparison. Historical tags require an additional archive and are not counted as new event reads. No claim about actual API charges, investor returns or prospective performance.
