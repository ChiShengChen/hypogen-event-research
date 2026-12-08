# dev72 paper-trading backtest: results (contaminated, no decision)

Run on 2026-12-08 under [PLAN.md](PLAN.md):

- **Arms:** P0, A1x, N and Nx on all seven backbones, 476 plans.
- **Failures:** none. 11 card arms had no card and count as no trade.
- **Cost:** US$12.46, against an estimate of US$18 and a cap of US$20.

dev72's events are from 2024, so the backbones may remember what happened to these stocks. **These tables are a pipeline demonstration, not evidence.**

## Sample

Of 24 events, 17 can be traded:
- **No listed equity (3):** FHLB Dallas, FHLB Topeka, and Blue Owl Credit Income, a non-traded BDC.
- **No Yahoo bars (4):** Soleno, Cartesian Growth II, European Wax Center and Pactiv Evergreen, all acquired, delisted or a SPAC.

## Main finding: the plan writers almost never trade

Each arm has 119 event × backbone cells. Most plans say no_trade:

| Arm | Trades | Trade rate | Direction |
|---|---:|---:|---|
| P0 (no hypothesis) | 15 | 13% | 14 short, 1 long |
| A1x | 9 | 8% | all short |
| N | 10 | 8% | all short |
| Nx | 11 | 9% | all short |

- **Who trades:** almost all trades come from Sonnet (18), Opus (15) and Luna (10). Astra, Terra, Sol and Haiku trade once or never.
- **Where the trades go:** six small and micro-caps (RPAY, KSCP, GANX, PMNT, STI, PCT). All but one trade is a short.
- **What the hypotheses change:** a hypothesis lowers the trade rate (13% to 8–9%), but the trades it keeps are on the same names.

## Returns (market-adjusted, net of 10 bp per side)

Mean per event (no_trade = 0), pooled over backbones, with the 95% issuer bootstrap CI:

| Arm | 20 days | 120 days (primary for dev72) | Plan's own exit |
|---|---:|---:|---:|
| P0 | −2.3% [−6.1, +0.0] | −0.1% [−5.5, +4.0] | −0.9% [−2.2, +0.2] |
| A1x | −1.8% [−5.5, +0.2] | −0.5% [−5.6, +3.4] | −0.7% [−2.0, +0.4] |
| N | −1.9% [−5.6, +0.1] | −0.5% [−5.6, +3.6] | −1.4% [−3.8, +0.8] |
| Nx | −2.0% [−5.8, +0.0] | −0.3% [−5.6, +3.6] | −1.6% [−4.1, +0.1] |

- **Per trade, the shorts lost.** GANX rose 75% in 20 trading days after its 2024-09-06 8-K, from 1.04 at entry to 1.82, and every arm that shorted it lost. STI fell 66% over 120 days, so its shorts won at 120 days but were often stopped out before.
- **Paired comparisons carry almost no information.** A1x − P0 at 120 days has 1 better and 3 worse cells out of 119, mean −0.4% [−1.5, +0.3]. No comparison, at any horizon, has more than 6 of its 119 cells where the two arms differ.
- **Reference strategies:** always-long earned +6.4% [−1.1, +16.3] at 20 days and −4.7% [−21.0, +12.4] at 120 days. Neither CI excludes 0.

## What this means for the holdout

With trade rates near 10%, the holdout's A1x − P0 comparison would rest on a handful of cells and would almost surely end as "no detectable difference", whatever the hypotheses contain. Spending the holdout plan budget on this design would buy little information.

[AMENDMENT-1.md](AMENDMENT-1.md) therefore adds a forecast that every plan must give: the probability that the stock beats SPY over the next 20 trading days. The forecast is scored on every event, as Brier skill and as a forecast-weighted long/short. Brier skill becomes the holdout's primary endpoint, and the trade measures above stay as secondary. The amendment adds no calls, and it was adopted before any holdout plan was generated.

## Version 2: the forecast (contaminated, no decision)

Version 2 ran P0 and A1x under [AMENDMENT-1.md](AMENDMENT-1.md): 238 plans, none failed, US$7.18. dev72 has now spent US$19.64 across both versions, against its US$20 cap. N and Nx did not run in version 2, because they would not fit the cap.

**The forecasts hardly move from 0.5.** Each arm has 119 forecasts:

| Arm | Mean p | SD of p | Share of forecasts ≠ 0.5 |
|---|---:|---:|---:|
| P0 | 0.478 | 0.041 | 36% |
| A1x | 0.483 | 0.035 | 29% |

- **GPT backbones:** Astra and Sol answer exactly 0.5 almost every time, and Terra and Luna nearly so.
- **Claude backbones:** Opus and Sonnet move off 0.5 most often, on 12–14 of 17 events, and they lean bearish, with mean p 0.45–0.46.
- **The outcome:** 12 of the 17 stocks beat SPY over 20 days, so the bearish lean is penalised.

**Skill at 20 days** (0.25 − Brier; 0 means no information):

| | Mean | 95% CI |
|---|---:|---:|
| P0 | −0.013 | [−0.030, +0.002] |
| A1x | −0.007 | [−0.019, +0.004] |
| **A1x − P0** | **+0.006** | **[+0.001, +0.012]**: 8 cells better, 3 worse |
| A1x − P0, forecast-weighted return | +0.2% | [+0.0, +0.6] |

**How to read this:**
- **Neither arm shows directional information.** Both skills are at or below 0.
- **A1x is less wrong, not right.** The hypothesis pulls Claude's forecasts slightly towards 0.5, which costs less in a sample where most stocks rose.
- **No decision follows.** dev72 is contaminated, and the difference comes from 11 cells.

For the holdout, the forecast measure works mechanically and separates the arms in more cells than the trade measure did (11 against 4). Most of its signal will still come from the three Claude backbones.
