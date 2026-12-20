# V19–V21 retrospective replay

The five V9 test origins and V15/V18 scores were known before this experiment.
This file restates the rules fixed before scoring, reconstructed after a workspace
restart. No external preregistration, new prospective claim or parameter promotion.

## Main analysis

Train on the same eight 2022-03 through 2023-03 origins as V18, with a twelve-month
outcome window and two additional calendar months before the first 2024-06 test.
Keep raw snapshots private. Use the V9 price exclusions, including corporate actions.
Retain nonpositive realized EPS in scoring. Generate calls before joining outcomes.
Use the same 540 price cases and the same 200 V15 directions. The primary comparison
is V21 versus V15 on the intersection. Always report coverage, abstentions, sign counts,
both constant signs on that same subset and full-panel results.

V19 uses StockLens listed-share breadth and volatility as of the last monthly close,
with at least 600 names. Use 60% and 40% thresholds for advance and decline.
A change between those broad trends is a reversal. Stress at a volatility ratio of
at least 1.25 takes precedence. Follow simple trend only outside mixed, reversal
and stress conditions. Never infer an absent snapshot from a later month.

V20 fits uncapped log EPS growth and log P/E change jointly on positive outcomes.
Use zero-intercept ridge 10 with the three bounded V16 predictors, twice current and
previous breadth minus one each and log turbulence clipped at +/- log 2.
Estimate the bivariate Gaussian error by the residual second moment about zero.
Use a separate Gaussian log-return branch with empirical mean, population variance
and training frequency for nonpositive EPS. Compare removing the market predictors
and setting only the off-diagonal covariance to zero. Report strict upward probability,
direction, Brier score, absolute error of the median forecast divided by opening
price, nominal 80% interval coverage and width, and calibration bins.

V21 takes the V20 sign only at a directional probability of at least 60%, outside
stress, with a strict common sign across all eight leave-one-training-month-out fits.
Show sensitivity at 50/55/60/65/70%, without selecting a new cutoff. Stratify by
period and state. Pair by origin and resample issuers 5,000 times using the V12
routine. These intervals do not address common market shocks or overlapping windows.

## Follow-up diagnostics

After the primary run, refit the same model on market features alone, inspect
the 340 V15 abstentions, and transfer the unchanged model to all archived
2024-06 through 2025-11 origins outside the original five months. Compare to
StockLens V26 on those rows only. The market-only fit appears in both aggregate
files for convenience. No follow-up arm affects live forecasts or thresholds.
