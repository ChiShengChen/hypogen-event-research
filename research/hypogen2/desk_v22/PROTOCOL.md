# V22 retrospective comparison

This is a new analysis of previously scored histories. Eligibility counts and earlier
V20 and StockLens results were known before fitting. No external preregistration.

- Join the original StockLens V32 inputs to V35 labels on issuer and origin. Require
  a unique match, a matching lagged membership vintage, at least five peers and the
  archived individual return identity. Follow the published V35 benchmark rule.
  No later updates, revised earnings, outcomes or lookup results in model features.
- Fit on March 2022 through March 2023, as for V20. Twelve-month targets mature
  by March 2024. Exclude April and May before starting the test in June 2024.
  Score all archived test months through November 2025. Never fit to these labels.
- Forecast simple price return less the median listed issuer return, and separately
  less the median same-industry return. Both medians exclude the focal stock.
  The latter is also the stock residual after removing the market and the
  industry-minus-market spread. No total return, index beta or trading claim.
- Keep the three bounded V16 origin features. Fit ridge with penalty 10 after
  subtracting training origin-month means from both predictors and responses.
  Clip the two training responses at +/-0.70 before centering. Anchor neutral
  inputs at zero. Limit forecasts to +/-0.25. Score uncapped realizations.
  Refit omitting only the projected EPS ratio, with the same preprocessing.
- Primary endpoint is mean absolute error of peer excess versus zero.
  Compare V35 and the refit without EPS. Also report sign, balanced accuracy,
  monthly Spearman correlation and within-sector same-month pair agreement.
  Constant directions and V20/V26 raw return scores are diagnostic controls.
  No thresholds chosen by performance. Re-sample issuers for paired error
  differences and report sensitivity to omitting a test month. The overlapping
  horizons and common shocks prevent interpreting these as independent dates.
- Evaluate separately using Desk V9 inputs on the intersection with matching
  prices and both benchmarks. Never substitute market returns for missing peer
  outcomes. The intersection overlaps the main test and must not be pooled.

## Exploratory diagnostics added after the primary scores

- Separate the archived V26 return score into its direct projected EPS factor
  and the remaining multiplier. Check both in the 490 cases and in 724 earlier
  cases. The earlier calendar contains V22 training origins and is excluded
  from any V22 performance claim.
- Compare firms that listed each other as peers at the same Desk origin.
  Score the ordering of their realized returns, excluding tied outcomes,
  crediting tied predictions by half and weighting months equally.
- These diagnostics change no predictions, coefficients, cutoffs or default.
