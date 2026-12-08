# Paper-trading backtest of hypothesis cards: preregistration

Status: **written 2026-12-08, before any trading plan was generated or any return computed.** `research/trade_backtest.py` seals this file's SHA-256 and refuses to run if it changes. Only price *availability* was checked beforehand: whether Yahoo has daily bars for each dev72 ticker.

## Question

The judge studies ask which hypothesis card a researcher would rather investigate. This backtest asks something else: if a trader turns each card into a trade, does the trade make money? And does it do better than a trade planned from the same filing with no hypothesis?

The outcome is a paper return computed from public daily prices. It is not a trading recommendation, and no order is placed.

## Arms

Each arm gives the plan writer a different hypothesis card, or none. The writer is the same backbone that wrote the card, with one shared prompt.

| Arm | Hypothesis card given to the plan writer |
|---|---|
| **P0** | none: the plan comes from the filing alone |
| **A1x** | Hypogen's validated shortlist, synthesised under the research-lead instruction |
| **N** | the native answer (#72's direct prompt) |
| **Nx** | the research-lead instruction without Hypogen's candidates |
| A1sr | Hypogen's own selected card (S1 + S2); runs only if the budget allows |

- **Cards are not regenerated.** dev72 uses the recorded cards. The holdout uses the cards from the holdout run (HOLDOUT.md).
- **A missing card:** an arm that delivered no card gets no plan and counts as no trade, as a product without a hypothesis would not trade.

## The plan

One call per event × backbone × arm, with the prompt `PLAN_PROMPT` in the module. It sees the target, the cutoff, the 8-K excerpt and the card. It returns:

- **direction:** long, short or no_trade
- **conviction:** 1–3, or 0 for no_trade
- **holding period:** 1–120 trading days
- **stop loss and take profit:** in % of the entry price, 0 for none
- **two text fields:** the prediction the trade expresses, and an exit signal

The exit signal is not backtested. A plan outside these ranges fails the attempt. After two failed attempts the arm counts as no trade.

## Execution and returns

- **Entry:** at the open of the first trading day after the filing date. Filings count as known at the end of that day, so the day-0 reaction is not captured.
- **Prices:** Yahoo daily bars. Opens are adjusted by the day's adjusted-close / close ratio, so splits and dividends are handled.
- **Primary measure:** direction only, exit at the close of trading day *h*. *h* is 120 for dev72, which matches the 180-calendar-day research horizon, and 20 for the holdout. Also reported: 5, 20 and 60 for dev72, and 5 and 60 for the holdout, once realised.
- **Secondary measure:** the plan's own rules. Exit at the first close that reaches the stop or the target, else at the close of the holding day.
- **Costs:** 10 bp per side. A no_trade scores 0. Short borrow cost is ignored.
- **Market adjustment:** each trade's return minus SPY's return over the same days, signed by the trade's direction. This is the **primary** return. The raw return is reported too.
- **Exclusions:** events with no listed common stock, and events whose ticker has no Yahoo bars at entry, are left out of every arm. Their reasons are listed in the report.

## Statistics

For each arm, backbone and horizon, the report gives:
- mean market-adjusted return per event, with no_trade as 0;
- the number and rate of trades;
- the hit rate, meaning the share of trades with a positive adjusted return;
- the mean adjusted return per trade.

**Pooled:** average over an event's backbones, then over events. The 95% CI comes from a bootstrap over events. Events are one per issuer, so this is the issuer cluster bootstrap. The pooled measure is reported for each arm's mean (against 0) and for each paired difference.

| Comparison | Role |
|---|---|
| A1x − P0 | primary: does Hypogen's hypothesis improve the trade? |
| N − P0, Nx − P0, A1sr − P0 | secondary |
| A1x − N, Nx − N | secondary |

- **Per backbone:** a sign test on the paired differences, with Holm across backbones within each comparison.
- **Reference strategies:** always long and always short, as market-adjusted returns.

## Decision rules

**Holdout, at 20 trading days, market-adjusted, pooled:**

| Outcome | Condition |
|---|---|
| The hypothesis improves the trade | the A1x − P0 CI lies above 0 |
| It hurts | the CI lies below 0 |
| No detectable difference | otherwise |

The same wording applies to each secondary comparison, without a decision attached. Any positive return requires the CI of the arm's own mean to lie above 0. Even then, one quarter of 8-Ks is far too small a sample for a strategy claim.

**dev72: no decisions.** Its events are from 2024, before the backbones' training data ends. The models may remember what happened to these stocks, and it was not possible to measure how much. dev72 is a pipeline demonstration, labelled **contaminated** in every table.

**Power:** with about 45 holdout events and 20-day small-cap adjusted returns near 15% standard deviation, the pooled CI half-width will be several percentage points. Only large effects can show.

## Budget and order

The user approved US$60 for plan calls on 2026-12-08, separate from the holdout's US$200. Prices are free.

**Order:** dev72 first, then the holdout once its cards exist. Within each study the arms run P0, A1x, N, Nx, then A1sr.

**Caps:** dev72 spends at most US$20. Before each arm, the module adds its estimate (dev72 cost per call on that backbone) to what has been spent. It does not start the arm if the sum would pass the study's cap or the US$60 total. A1sr runs last and only if it fits.

## Threats and non-claims

- **Survivorship:** Yahoo drops delisted tickers. In dev72, four acquired or delisted issuers have no bars and are excluded. Acquisitions often carry positive returns.
- **Leakage:** dev72 is contaminated (above). The holdout filings date from October to December 2026, likely after the backbones' training data.
- **Day-0 reaction:** entering at the next open misses the reaction on the filing day.
- **Execution:** daily closes only, no intraday stops, no slippage beyond the 10 bp cost, no borrow cost.
- **Small samples:** about 17 tradable dev72 events and about 45 holdout events. Results are effect sizes with wide intervals.

## Outputs

- `output/trade-backtest/<study>/`, which holds:
  - `backtest-seal.json`;
  - `calls/` and `plans/`;
  - `prices/`, the cached Yahoo bars;
  - `report/`: `trades.csv`, `arms.csv`, `comparisons.csv` and `summary.json`.
- `docs/experiments/trade-backtest/tickers-<study>.json`: the ticker for each event and its source. dev72's tickers were curated by hand and checked against Yahoo's company names. The holdout's are read from the `dei:TradingSymbol` tag on the cached 8-K cover page.
