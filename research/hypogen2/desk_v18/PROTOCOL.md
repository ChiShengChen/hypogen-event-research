# Core 1.3 replay design, 2026-12-20

This is exploratory reuse. V15 outcomes and its aggregate 104/200 price score
are already known. Freeze the rules before scoring the new arms. No selection
on the five V9 origin quarters and no revision of forward registrations.

## V16 and V17

Fit using archived StockLens revision rows dated 2022-03 through 2023-03 only.
Allow twelve months to maturity plus a two-month embargo. Apply no earlier
than 2024-06. Use only original EPS, spot, spot P/E and the prior historical
P/E hurdle as predictors. Never use revised EPS, observed updates, future
thresholds or fitted price columns. Apply to V9 expanded inputs using V6
four-quarter EPS, historical trailing EPS and at least five prior monthly
multiples excluding the origin month. No live sector or analyst labels.

Predictors are bounded natural logs of forecast/trailing EPS, spot P/E
relative to the prior historical median, and spot P/E divided by 20. Demean
each training origin month within each task, penalize unstandardized slopes
with ridge 10, fit no intercept. Score against a zero drift reference.
Clamp log ratios to +/- log 2. V16 predicts the log price change directly.
On positive mature EPS only, V17 fits log EPS growth and log P/E change
separately. Multiply their implied EPS and multiple for the joint forecast.
Compare both legs separately, including a raw EPS times dynamic P/E control.

All models produce calls before scoring. Use original V9 price exclusions.
Primary comparison on exactly the V15 directional subset, reporting direction
against unchanged V15 and always-up, full-panel results, error divided by
opening price, positive-denominator P/E log errors, per-period and
issuer-cluster paired bootstrap diagnostics. Include price cases with
nonpositive eventual EPS. Flag missing inputs. Do not silently drop cases.

## V18

After-hours quarterly releases only. Keep exact timed and end-of-day imputed
events separate. For each, lock year-ago same-quarter EPS on the same basis
and 21 synchronized closing observations through the announcement date.
Require the release after the local 13:30 close. Forecast the direction of
issuer return minus TAIEX from the first subsequent session open to the
fifth subsequent close, plus a one-session diagnostic. Score = four times
EPS change divided by pre-event close, less one quarter of the preceding
20-session relative log return. A zero score abstains. Compare EPS change
alone, run-up reversal alone and always positive. No post-release prices
may reach the scorer. The year-ago value is a seasonal proxy, not consensus.
Skip missing bars and unmatched sources. No trading profit claim.
