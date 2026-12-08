# Amendment 1 to the paper-trading backtest: a forecast on every event

Status: **written 2026-12-08, after the dev72 v1 run and before any holdout plan was generated.** `research/trade_backtest.py` (version 2) seals this file's SHA-256 together with [PLAN.md](PLAN.md). PLAN.md is left as it was, because the dev72 v1 seal holds its hash.

## Why

On dev72, which is contaminated and used only as a demonstration, the plan writers almost never traded ([RESULTS-dev72.md](RESULTS-dev72.md)):
- **Trade rates:** 8–13% of the 119 event × backbone cells per arm, nearly all shorts on a few micro-caps.
- **Primary comparison:** A1x − P0 differed in only 4 cells.

At that rate, the holdout's preregistered comparison would end as "no detectable difference" whatever the hypotheses contain. This amendment adds a measure that every plan must give, so that every event is scored. The user approved it on 2026-12-08.

## What changes

1. **The prompt and schema gain one field.** `p_outperform` is the probability, from 0 to 1, that the stock's return from the entry open to the close of trading day 20 is above SPY's over the same days. Every plan must give it, including no_trade plans. A value outside [0, 1] fails the attempt. Nothing else in the prompt changes, except that the field is listed as item 6.
2. **A missing forecast counts as 0.5.** An arm that delivered no card, or a plan that failed twice, gets p = 0.5, which means no information. This mirrors no_trade = 0 for returns.
3. **New measures at 20 trading days**, on every tradable event, with outcome y = 1 when the stock's raw 20-day return beats SPY's:
   - **skill** = 0.25 − (p − y)². This is Brier skill against the uninformed forecast 0.5: 0 means no information, and higher is better.
   - **weighted** = (2p − 1) × (stock − SPY) − |2p − 1| × 20 bp. This is a long/short position sized by the forecast.
4. **New primary endpoint (holdout):** A1x − P0 on skill, pooled by event, with the issuer cluster bootstrap.
   - *The hypothesis improves the forecast* when the CI lies above 0.
   - *It hurts the forecast* when the CI lies below 0.
   - *No detectable difference* otherwise.
5. **The forecast's own information:** each arm's pooled skill is reported with its CI. "Has directional information" requires the CI to lie above 0.
6. **The original trade measures stay, as secondary.** These are the adjusted returns at the fixed horizons and by the plan's own rule, including A1x − P0 at 20 days. Their decision wording is unchanged but no longer primary. Secondary comparisons (N, Nx and A1sr against P0, and A1x and Nx against N) now apply to skill and weighted as well.
7. **Output folders:** version 2 writes to `<study>-v2`. dev72 v1 stays in `dev72/` as recorded. The price cache is shared.
8. **Budget:** unchanged. The budget is US$60 in all, and dev72 may spend at most US$20 across v1 and v2.
   - **Spend:** counted over every folder of the study.
   - **Estimates:** now use measured plan-call costs per backbone when they exist. On dev72 these averaged US$0.026 a call, against US$0.038 for the native-call proxy.
   - **dev72 v2:** runs P0 and then A1x, as far as the US$20 cap allows. Like v1, it is a contaminated demonstration that the forecast varies and the pipeline holds.

## Unchanged

- **Execution:** entry at the first open after the filing date, Yahoo bars, 10 bp per side, SPY adjustment.
- **Arms and their order:** P0, A1x, N, Nx, then A1sr if the budget allows.
- **dev72:** still contaminated, with no decision.
- **Threats:** survivorship, the missed day-0 reaction, and the small sample.

The forecast measure adds one threat of its own: a model can give 0.5 everywhere and score skill 0. The report therefore shows each arm's mean and spread of p, and the share of plans with p ≠ 0.5.
