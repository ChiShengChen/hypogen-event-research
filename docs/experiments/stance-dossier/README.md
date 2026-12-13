# Stance dossiers: a hypothesis card with its playbook, the issuer's filed numbers and a valuation reading

Status: **built and checked offline on 2026-12-13.** No model was called for this module. The dossiers below were built from cards and playbooks that earlier studies had already produced. The cards of the review-and-patch arm (Nr4) have no playbooks yet, and running the decomposer on them is the one step that costs money (see Next).

## Why

Three pieces existed and did not meet:

- a hypothesis card (seven text fields, from any generation arm);
- a stance playbook ([`../stance-playbook/README.md`](../stance-playbook/README.md)), which turns a card into signposts that SEC XBRL data can settle;
- the product's valuation research (`research_app/earnings.py`), which takes a quarter's operating baseline and a set of `HypothesisDriverLink` records and computes scenario earnings and a P/E value.

The playbook README lists valuation as not built. A card's own `public_check` field usually tells the reader to go and look up cash, expenses and share count in the latest 10-Q. A dossier does that lookup, puts the playbook's zones in reported dollars, says what crossing each threshold is worth, and writes the part the product's valuation code can take as its input.

## What a dossier holds

`research/stance_dossier.py`, `build()`. One JSON record and one Markdown page (zh-TW) per card.

| part | content | source |
|---|---|---|
| 一、假說 | The card, unchanged. | the generation arm |
| 二、劇本 | Each signpost with its baseline, the two thresholds as reported numbers, the stance and probability of each zone, how many of the issuer's past periods fell in each zone, the expected filing date, and the settlement once the filing exists. Then, for each stance, what it needs to see. | `stance_playbook`, `stance_decompose` |
| 三、財報研究 | Latest quarter, trailing twelve months and balance sheet as public at the cutoff, each with its accession number. Margins, growth, free cash flow, net debt, and a burn rate and runway for an issuer that loses money. | SEC companyfacts |
| 四、估值銜接 | The valuation method that fits the issuer. With a price: market value, enterprise value and multiples. For each signpost, what moving from the baseline to each threshold is worth. For an operating metric in a quarter, records in the product's schema with the effect the product's own code computes. | this module, `research_app.earnings` |
| 五、尚缺 | What a researcher still has to supply or check. | this module |

## Rules

**Point in time.** Every number is the version public at the cutoff (the event date). A later restatement is ignored. Trailing twelve months is the sum of the last four quarters; when a quarter is missing, the latest fiscal year stands in and is labelled.

**Baseline.** A signpost compares a future period with an earlier one. When that earlier period is itself not filed at the cutoff, the latest filed value stands in and the row is marked provisional. The settlement always uses the value the settling filing reports, and the page shows both sets of thresholds when they differ.

**Channels.** A metric reaches value through one channel. A sum or difference of metrics has a channel only when every term agrees.

| channel | metrics | what the reading gives |
|---|---|---|
| revenue | `revenue` | Change in revenue and its share of trailing revenue. When gross profit is reported: earnings per share, with the extra revenue carried at the latest quarter's gross margin and operating expenses held fixed. With a price and a loss-making issuer: per-share value at constant EV/sales. |
| pre-tax income | `gross_profit`, `operating_income`, `net_interest_income`, `investment_income`; with the opposite sign `interest_expense`, `rd_expense`, `sga_expense` | Net income and earnings per share for the period, the annual figure if the change lasts, and its share of trailing earnings. With a price: per-share value at constant P/E. |
| net income, EPS | `net_income`, `eps_diluted` | The same, without the tax step. |
| cash | `cash`, `cash_and_restricted`, `operating_cash_flow`; with the opposite sign `capex`, `share_repurchase` | Change in cash, per share, as months of runway, and as a share of market value. |
| debt | borrowings and lease liabilities | Change in debt, per share and as a share of market value. No direction is implied: new debt usually arrives with new cash. |
| shares | `shares_outstanding`, `diluted_shares` | Dilution, and the change in each share's claim on unchanged income. With a price: proceeds at that price and the months of runway they buy. |
| none | `total_assets`, `investments_fair_value`, mixed expressions | No reading; listed under 尚缺. |

**Tax.** A pre-tax change is taxed at 21% when trailing net income is positive and not at all otherwise. This is the statutory rate, not the issuer's.

**Method.** P/E when trailing diluted EPS is positive. Earnings growth when net income is positive but EPS is not, or is not reported (preferred dividends above net income, or no listed common stock). EV/sales when there is revenue but no profit. Cash runway and dilution otherwise.

**Price.** Optional, from a file the researcher supplies: `{event id: {"price", "at", "source"}}`, dated on or before the cutoff. Market value is the price times the cover-page share count. If that is outside 0.2 to 5 times the last reported public float, the page says the price may be split-adjusted.

**Against the stance.** The reading is arithmetic. A card can call a spending cut bearish because it reads the cut as forced, while the arithmetic shows higher earnings this quarter. The page marks every threshold where the two point in opposite directions, because that is where the card's argument is not about the amount itself.

**Records for the product.** `LEVERS` maps `revenue`, `gross_profit`, `rd_expense`, `sga_expense` and `operating_income` onto the three things `research_app.earnings` models: segment revenue, gross margin and operating expenses. A change in operating income enters as the opposite change in operating expenses. For such a metric in a single quarter, the dossier writes:

- an `OperatingBaseline` for the forecast quarter, carried forward from the latest filed quarter, with the filing's accession number as its evidence id;
- one `HypothesisDriverLink` (`origin: "model_draft"`) for each of bull and bear whose zone lies wholly above or below the thresholds. The change entered is the least that stance claims: from the baseline to the threshold;
- the effect on revenue, operating income, net income and EPS, computed by `earnings.compile_driver`. A test checks that it equals the reading's own figure.

The product's `PEValuation` also needs a pre-event annual EPS estimate, the prior multiple and a multiple for each scenario. SEC data has none of these, so every dossier lists them under 尚缺.

## What was run

All offline, from records already on disk. `now` is 2026-12-13.

| cards | n | with financials | with a playbook | signposts | with a valuation reading | with records for the product |
|---|---|---|---|---|---|---|
| holdout N (7 backbones × 48 events) | 336 | 322 | 85 | 143 | 62 | 2 |
| holdout A1 | 336 | 322 | 59 | 79 | 48 | 8 |
| holdout A1x | 336 | 322 | 86 | 127 | 70 | 7 |
| holdout Nx | 336 | 322 | 78 | 114 | 51 | 0 |
| **holdout, all** | **1,344** | **1,288** | **308** | **463** | **231** | **17** |
| dev72 sample (the 20 cards decomposed on 2026-12-09) | 20 | 20 | 11 | 16 | 11 | 1 |

What this shows:

- **The financial research part is nearly always there** (96% of holdout cards; 46 of 48 issuers have a periodic report in XBRL). It does not depend on the card.
- **The playbook is the bottleneck.** 23% of holdout cards translate into signposts. The rest get the card, the financial statements and a list of what is missing. This is the decomposer's coverage, measured before this module existed.
- **Three quarters of cards with a playbook get a valuation reading** (231 of 308). The rest have no baseline in XBRL (131 of 463 signposts) or a metric with no channel (19).
- **Few signposts reach the product's earnings model** (17 cards). The holdout events are 8-Ks, so most signposts are about financing: debt 117, shares 97, cash 55, against revenue 29. The product models operations.
- **The holdout signposts are all pending.** They settle from February 2027.
- **On the dev72 sample the loop closes.** These are 2024 events. 15 of 16 signposts settled against later filings, 12 of 20 cards have a price, and 5 of the 11 playbooks had a provisional baseline that moved once the comparison period was filed.
- **22 of 628 threshold readings point against the card's stance.**
- **The price check works.** The dev72 price file holds 17 closes un-adjusted for the splits listed in the cached bars. One issuer (N21) split after the cached window; its market value came out at 13.9 times the public float and the page says so.

## Examples

Real output, unedited, from the dev72 sample:

- [`examples/N08-NiSource-interest-expense.md`](examples/N08-NiSource-interest-expense.md): a profitable issuer with a price. Two interest-expense signposts, P/E 20.4, each threshold worth about one dollar a share at a constant multiple. Both settled.
- [`examples/N11-FuelCell-lease-liabilities.md`](examples/N11-FuelCell-lease-liabilities.md): a loss-making issuer with a price un-adjusted for a later 1:30 split. Runway 13 months. The baseline moved at settlement.
- [`examples/N24-Pactiv-operating-income.md`](examples/N24-Pactiv-operating-income.md): an operating-income signpost with records for the product and the effect the product computes.
- [`examples/N01-Soleno-share-count.md`](examples/N01-Soleno-share-count.md): no revenue and no price. The reading stops at dilution.

## Limits

- **Coverage.** A dossier is complete for about one card in six on the holdout (231 of 1,344 have both a playbook and a reading). This module does not change which cards translate.
- **Not validated.** Nothing here shows the readings are right. They are arithmetic on filed numbers under stated rules. No outcome has been scored.
- **A sensitivity, not a target price.** Each reading takes one signpost alone, moves it from the baseline to a threshold, and holds the multiple constant. It does not combine signposts or weight stances by probability.
- **Persistence is not decided.** The page gives the single-period figure and the annual figure "if it lasts". Which applies is the researcher's call.
- **Debt concepts.** 29 of 46 holdout issuers report none of the playbook module's mapped borrowing concepts. For them net debt and enterprise value are left empty, and the page says the issuer may have no debt or may use other concepts.
- **Stale filings in the cache.** For 3 of 46 issuers the latest report in companyfacts ends more than 150 days before the cutoff. The page flags it.
- **Share classes.** Issuers with several share classes often have no usable share count in companyfacts, so a supplied price cannot become a market value (2 of the 20 dev72 cards).
- **Prices.** The dev72 price file was made from Yahoo daily bars cached by the trade backtest. Yahoo adjusts closes for every later split and the cache lists only splits up to 2025-04-15. The public-float check is the only guard against a later one.
- **Segments.** companyfacts carries no segment data. Baselines for the product use one segment named `consolidated`.

## Cost

US$0. No model call was made. A request to run the decomposer on the 48 Nr4 cards was not approved in the session and did not run.

## Next

1. **Decompose the Nr4 cards** (dev72, Terra and Astra, 48 cards): about US$0.9 with the fixed decomposer. This gives dossiers for the arm being carried forward, and it shows whether Nr4's rule that thresholds be checkable from filed documents raises the share of cards that translate. Decomposing the native cards of the same events (another US$0.9) gives the comparison.
2. **A playbook written with the financial statements in view.** The decomposer only translates, by design, so that arms can be scored fairly. For the product, a writer that sees the profile could set thresholds from the issuer's own numbers instead of a default band, and could choose metrics the issuer actually reports. That would raise coverage. It needs model calls and its own check against inventing claims.
3. **Combine stances into a value range.** Weight each stance by its probability and give one range per card. This needs a rule for signposts that disagree.
4. **Import into the workbench.** The driver-link records validate against the product's schema, but nothing loads them into a research case yet, and the evidence ids (`sec:<accession>`) do not exist as documents in the store.

## Files

- `research/stance_dossier.py`: `profile`, `frame`, `signpost_row`, `stances`, `driver_links`, `build`, `render`, and the commands `decompose` and `build`.
- `tests/test_stance_dossier.py`: 9 offline tests.
- `dev72-sample20.json`: the 20 card references of the dev72 sample.
- `prices-dev72.json`: 17 closes on the last trading day before each dev72 event.
- `results/`: the summary each build printed.
- `examples/`: four dossiers.

```
python -m research.stance_dossier build --study dev72 --cards docs/experiments/stance-dossier/dev72-sample20.json \
    --root <checkout with output/> --events-root . --playbooks <root>/output/stance-playbook/decompose/dev72/playbooks \
    --prices docs/experiments/stance-dossier/prices-dev72.json --now 2026-12-13
python -m research.stance_dossier build --study holdout --run holdout --arm N --root <root> --events-root . \
    --playbooks <root>/output/stance-playbook/decompose/holdout/playbooks --now 2026-12-13
```
