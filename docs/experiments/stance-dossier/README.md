# Stance dossiers: a hypothesis card with its playbook, the issuer's filed numbers and a valuation reading

Status: **built on 2026-12-13 and run on 1,460 cards.** The module itself calls no model. Most dossiers below were built from cards and playbooks that earlier studies had already produced. Two steps were paid: the fixed decomposer on the 48 cards of the review-and-patch arm (Nr4) and on the 48 native cards of the same events, US$2.06; and the writer's first run on the 48 Nr4 cards, US$1.85.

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

**Price.** Optional, from a file the researcher supplies: `{event id: {"price", "at", "source"}}`, dated on or before the cutoff. Market value is the price times the more recent of the cover-page and balance-sheet share counts; the page warns when that count is more than 150 days old. If the market value is outside 0.2 to 5 times the last reported public float, the page says the price may be split-adjusted.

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
| dev72 Nr4 (Terra and Astra × 24 events) | 48 | 48 | 14 | 19 | 13 | 0 |
| dev72 N, the native cards of the same events | 48 | 48 | 11 | 15 | 9 | 0 |

What this shows:

- **The financial research part is nearly always there** (96% of holdout cards; 46 of 48 issuers have a periodic report in XBRL). It does not depend on the card.
- **The playbook is the bottleneck.** 23% of holdout cards translate into signposts. The rest get the card, the financial statements and a list of what is missing. This is the decomposer's coverage, measured before this module existed.
- **Three quarters of cards with a playbook get a valuation reading** (231 of 308). The rest have no baseline in XBRL (131 of 463 signposts) or a metric with no channel (19).
- **Few signposts reach the product's earnings model** (17 cards). The holdout events are 8-Ks, so most signposts are about financing: debt 117, shares 97, cash 55, against revenue 29. The product models operations.
- **The holdout signposts are all pending.** They settle from February 2027.
- **On the dev72 sample the loop closes.** These are 2024 events. 15 of 16 signposts settled against later filings, 12 of 20 cards have a price, and 5 of the 11 playbooks had a provisional baseline that moved once the comparison period was filed.
- **22 of 628 threshold readings point against the card's stance.**
- **The price check works.** The dev72 price file holds 17 closes un-adjusted for the splits listed in the cached bars. One issuer (N21) split after the cached window; its market value came out at 13.9 times the public float and the page says so. A reported public float below US$1 million is treated as a tagging error and ignored (one issuer reports 33 dollars).

## Nr4 against the native cards

Run on 2026-12-13 with the fixed decomposer (`claude-sonnet-5-5`), on dev72's 24 events for Terra and Astra. These are 2024 events, so most signposts have settled.

| backbone | Nr4 cards with a playbook | native cards with a playbook | both | only Nr4 | only native | neither |
|---|---|---|---|---|---|---|
| Terra | 11 of 24 | 7 of 24 | 5 | 6 | 2 | 11 |
| Astra | 3 of 24 | 4 of 24 | 3 | 0 | 1 | 20 |
| both | 14 of 48 | 11 of 48 | 8 | 6 | 3 | 31 |

- **No difference is shown.** Six events translate only for Nr4 and three only for the native card (exact sign test p = 0.51; Terra alone 6 against 2, p = 0.29).
- **The reason for abstaining changes on Terra.** Native Terra cards mostly fail because they name no financial number (non-financial event 7, direction unstated 6 of 17). Nr4 Terra cards mostly fail because the number they name is outside the 25 mapped concepts (no standard concept 6, company-defined metric 3 of 13). Nr4's rule that thresholds be checkable from filed documents makes the claim concrete, and the claim then lands on a line item the playbook module cannot read.
- **Astra's cards rarely translate under either arm.** Astra names specific items: the net proceeds of one at-the-market agreement, the principal repaid from one bond, the face value of one class of note (no standard concept: 14 of 21 Nr4 abstentions, 10 of 20 native).
- **What the unmapped claims are.** Of the 34 Nr4 abstentions: 20 name a line item or note figure with no mapped concept, 8 are events with no number, 4 are company-defined operating metrics (occupancy, same-store sales, output), 2 state no direction. By my reading of the 34 reasons, about half name something a broader filed number could stand in for: proceeds from share issuance, debt repaid, restructuring and impairment charges, revenue for an occupancy claim. That is a reading, not a count from a rule.
- **Settled signposts, for the record only.** Nr4: 16 settled, mean ranked probability score 0.215 against 0.226 for uniform probabilities. Native: 11 settled, 0.254 against 0.232. The events are inside the backbones' training data, the probabilities come from a fixed rule, and the counts are small. This says nothing about which arm forecasts better.

## A writer for the dossier (first run 2026-12-13)

`research/stance_writer.py` is a second way to get a playbook from a card. It exists because the fixed decomposer abstains on 34 of the 48 Nr4 cards, 20 of them because the card names an item outside the 25 mapped concepts. The decomposer stays as it is: it is the instrument the holdout is scored with.

The writer differs in two ways:

1. **It sees what the issuer files.** The prompt lists every metric the issuer reported before the cutoff, with the latest value and its period. The list is wider: 23 more us-gaap concepts (proceeds from share issuance, debt raised and repaid, financing and investing cash flow, acquisitions, dividends, cost of revenue, operating expenses, restructuring, impairment, stock compensation, depreciation, pretax income, tax, equity, total liabilities, inventory, receivables, deferred revenue, trust assets, two FHLB obligations). On the 48 Nr4 cards the prompt lists 14 to 33 metrics per issuer (median 26), of which 6 to 16 come from the wider list.
2. **It may use a proxy.** When the card's claim falls on an item with no concept (the proceeds of one at-the-market agreement, the principal of one bond, an occupancy rate), the writer may name the filed number with a direct accounting relation to it. The signpost is then marked `proxy` and must state what else moves that number. The page prints this under the card's sentence.

What stays the same: the quoted sentence must be a verbatim piece of the card, the period must be reported after the cutoff, the direction is the card's, probabilities come from the same fixed rule, and thresholds are filled only when the card states them. The writer does not forecast. A claim that something happens at all (any stock sold, any debt repaid) is asked as a level against zero, because zero is the card's own threshold.

The wider list exists only inside `stance_writer.vocabulary()`. Outside it the playbook module has its 25 metrics and the decomposer's prompt is unchanged; a test checks both.

**First run: the 48 Nr4 cards of dev72 (Terra and Astra), 49 calls, US$1.85.** The quote was US$1.7 with a cap of 70 calls.

| | fixed decomposer | writer |
|---|---:|---:|
| cards with a playbook | 14 | 37 |
| signposts | 19 | 84 |
| of them proxies | 0 | 58 |
| cards whose signposts are all proxies | 0 | 18 |
| cards with a signpost on the core claim | — | 25 |
| signposts settled by XBRL | 16 | 76 |
| cards with a valuation reading | 13 | 37 |
| cards with records for the product | 0 | 4 |

The 11 abstentions are claims on operating measures no statement carries (store openings, occupancy, a filing date) or cards that state no direction.

**The coverage is mostly proxies, and most proxies are coarse.** I read each of the 58 against its card ([`results/dev72-Nr4-written-proxy-reading.json`](results/dev72-Nr4-written-proxy-reading.json)). This is one reading, by the session that ran the writer, not blind to the arm.

| Grade | Count | What it means | Example |
|---|---:|---|---|
| tight | 12 | a direct accounting relation; the number would mostly not move this way if the claim were false | share-issuance proceeds for "the company sells stock under the new ATM" (N01) |
| partial | 7 | one-sided or mistimed | acquisition payments for "signs an acquisition agreement": payment follows closing, not signing (N14) |
| coarse | 38 | a consolidated line that mostly moves for other reasons | total revenue for "same-store cash rent rises" at a REIT that buys and sells properties (N03) |
| misread | 1 | the signpost does not say what the sentence says | an inequality across three quantities turned into "operating cash flow flat" (N19 Astra) |

- **What the count is worth.** 19 cards have at least one signpost that is not a proxy, against the decomposer's 14. Adding tight proxies gives 24 of 48. The jump to 37 comes from coarse proxies.
- **The writer does say so.** Every proxy carries its confound, and several say outright that crossing the threshold would not establish the claim (N22 Astra).
- **Ratios split into parts.** A playbook metric can be a sum or a difference, not a ratio. "SG&A as a share of revenue falls" became one signpost on SG&A and one on revenue (N10), and neither settles the ratio.
- **Settlement of a coarse proxy says little.** 76 of the 84 signposts settle, because dev72's events are from 2024. A settled coarse proxy reports that a consolidated line moved, not that the card was right. The dossier prints the confound under each one; nothing downstream discounts it yet.

The writer's records still must not be compared with the decomposer's as if they measured the same thing, and must not be used to score arms against each other.

**An asymmetry the proxies expose.** An item listed only when it happens has no fact in a period where it did not happen. "The company sold stock" can settle; "the company sold none" cannot, because the filing has no line. The page now says when the period's report is in and the line is missing, and does not settle it. This already occurs once in the Nr4 dossiers built from the decomposer and twice in the native ones.

## Examples

Real output, unedited, from the dev72 sample:

- [`examples/N08-NiSource-interest-expense.md`](examples/N08-NiSource-interest-expense.md): a profitable issuer with a price. Two interest-expense signposts, P/E 20.4, each threshold worth about one dollar a share at a constant multiple. Both settled.
- [`examples/N11-FuelCell-lease-liabilities.md`](examples/N11-FuelCell-lease-liabilities.md): a loss-making issuer with a price un-adjusted for a later 1:30 split. Runway 13 months. The baseline moved at settlement.
- [`examples/N24-Pactiv-operating-income.md`](examples/N24-Pactiv-operating-income.md): an operating-income signpost with records for the product and the effect the product computes.
- [`examples/N01-Soleno-share-count.md`](examples/N01-Soleno-share-count.md): no revenue and no price. The reading stops at dilution.

From the Nr4 cards:

- [`examples/N05-CocaCola-Nr4-borrowings.md`](examples/N05-CocaCola-Nr4-borrowings.md): total borrowings and interest expense after a US$3 billion bond. One signpost settled for the bear case and one for the base case.
- [`examples/N08-NiSource-Nr4-capex.md`](examples/N08-NiSource-Nr4-capex.md): the card reads higher capital spending as bullish for a utility; the cash arithmetic points the other way and the page says so.

## Limits

- **Coverage.** A dossier is complete for about one card in six on the holdout (231 of 1,344 have both a playbook and a reading) and for 13 of the 48 Nr4 cards. This module does not change which cards translate.
- **Not validated.** Nothing here shows the readings are right. They are arithmetic on filed numbers under stated rules. No outcome has been scored.
- **A sensitivity, not a target price.** Each reading takes one signpost alone, moves it from the baseline to a threshold, and holds the multiple constant. It does not combine signposts or weight stances by probability.
- **Persistence is not decided.** The page gives the single-period figure and the annual figure "if it lasts". Which applies is the researcher's call.
- **Debt concepts.** 29 of 46 holdout issuers report none of the playbook module's mapped borrowing concepts. For them net debt and enterprise value are left empty, and the page says the issuer may have no debt or may use other concepts.
- **Stale filings in the cache.** For 3 of 46 issuers the latest report in companyfacts ends more than 150 days before the cutoff. The page flags it.
- **Share classes.** Issuers with several share classes often have no usable share count in companyfacts, so a supplied price cannot become a market value (2 of the 20 dev72 cards).
- **Prices.** The dev72 price file was made from Yahoo daily bars cached by the trade backtest. Yahoo adjusts closes for every later split and the cache lists only splits up to 2025-04-15. The public-float check is the only guard against a later one.
- **Segments.** companyfacts carries no segment data. Baselines for the product use one segment named `consolidated`.

## Cost

US$2.06, all for the decomposer: 50 calls for the 48 Nr4 cards (US$1.13) and 51 calls for the 48 native cards (US$0.92). The estimate given beforehand was US$1.8. Everything else ran offline.

## Next

1. ~~Decompose the Nr4 cards.~~ Done; see above.
2. ~~Run the writer.~~ Done; see above. What it leaves open: a grade on each proxy (the writer could be asked for it, and a reader would still have to check), ratio metrics in the playbook schema, and a rule for how much a settled coarse proxy should count. Setting thresholds from the issuer's own numbers is left out on purpose; that would be forecasting.
3. **Combine stances into a value range.** Weight each stance by its probability and give one range per card. This needs a rule for signposts that disagree.
4. **Import into the workbench.** The driver-link records validate against the product's schema, but nothing loads them into a research case yet, and the evidence ids (`sec:<accession>`) do not exist as documents in the store.

## Files

- `research/stance_dossier.py`: `profile`, `frame`, `filed`, `signpost_row`, `stances`, `driver_links`, `build`, `render`, and the commands `decompose`, `write` and `build`.
- `research/stance_writer.py`: the wider metric list, `vocabulary`, `check`, `prompt`, `write`.
- `tests/test_stance_dossier.py`: 9 offline tests. `tests/test_stance_writer.py`: 8 offline tests.
- `dev72-sample20.json`: the 20 card references of the dev72 sample.
- `prices-dev72.json`: 17 closes on the last trading day before each dev72 event.
- `results/`: the summary each build printed.
- `examples/`: six dossiers.

```
python -m research.stance_dossier build --study dev72 --cards docs/experiments/stance-dossier/dev72-sample20.json \
    --root <checkout with output/> --events-root . --playbooks <root>/output/stance-playbook/decompose/dev72/playbooks \
    --prices docs/experiments/stance-dossier/prices-dev72.json --now 2026-12-13
python -m research.stance_dossier build --study holdout --run holdout --arm N --root <root> --events-root . \
    --playbooks <root>/output/stance-playbook/decompose/holdout/playbooks --now 2026-12-13
# the writer (paid): records go to <root>/output/stance-dossier/<run>-<arm>-written
python -m research.stance_dossier write --study dev72 --run dev72-revise-v4 --arm Nr4 --root <root> --events-root . --max-calls 70
python -m research.stance_dossier build --study dev72 --run dev72-revise-v4 --arm Nr4 --written --root <root> --events-root .
```
