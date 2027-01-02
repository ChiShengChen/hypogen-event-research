# Collection test: results so far

Run on 2026-12-22. Protocol in `PROTOCOL.md`; decoded votes and audits in `summary.json`. The forecasts were committed before judging (`df41de2`) and are scored when the quarters are reported, so this is the first half of the result.

## Outcome

**By the rule fixed in advance, the collector is kept.** It needed a lead of three events over free search and no more confirmed errors. It has a lead of five and one confirmed error against two.

| Pair, twelve events | First preferred | Second preferred | Undecided |
|---|---|---|---|
| hypogen vs free | **8** | 3 | 1 |
| hypogen vs headline | 12 | 0 | 0 |
| free vs headline | 12 | 0 | 0 |

| | headline | hypogen | free |
|---|---|---|---|
| Errors listed by both auditors | 2 | 1 | 2 |
| Errors listed by at least one auditor | 3 | 6 | 3 |
| Sourced names beyond the headline (auditor 1 / 2) | 0 / 0 | 33 / 35 | 24 / 25 |
| Sampled source claims supported | none | 24 of 24 | 23 of 24 |

It is the first run in which a Hypogen component beats a control with the same budget.

## How firm is it?

- **Material beats no material: firm in this sample.** 24 of 24 comparisons, both orders agreeing.
- **Hypogen's collection beats free search: suggestive.** Eight to three among decided events would arise by chance about 23% of the time (two-sided sign test). There is one collection per arm and event, so part of the difference is the luck of a search.
- **The error count is not clearly in its favour.** The rule counts errors that both auditors list. Counting every error that either lists, hypogen has six and free three. Most are citations: a correct fact with the wrong source id.
- **Length may play a part.** In 8 of the 11 decided hypogen-free pairs the longer answer won. Mean answer length was 1,038 characters for hypogen, 1,002 for free and 910 for headline.
- Judges are from the generator's model family and measure usefulness, not truth.

## Why it may be better

This is a reading of the judges' reasons, not a tested claim. The collector's rounds send the model back for corrections and separate filings, then for suppliers, customers and limits. That found terms the free search missed: the minimum order commitment and dated milestone payments at Navitas (G01), component shortages at Gentex (G03), the ship and its yard at Viking (G12). Free search did better where the question was one of financial basis or unit economics: the restated base at SKF (G04), revenue per store week at BJ's (G08), unit-revenue guidance at JetBlue (G09).

The third round also brings in weak material. Judges criticised a 2018 engine document in the JetBlue answer.

## What was tested is not what production does

- The production trigger asked for a search in **none** of these twelve events. As shipped, Hypogen would have been the headline arm here.
- The three-round `discovery.collect` had to be called directly, with a cutoff after the collection. With the present moment as cutoff it drops every source (`FEASIBILITY.md`).
- A Claude agent did the searching and reported the URLs it had seen. The gates rejected nothing, so they made no difference in this run; the result is due to the search instructions.

## Departures from the protocol

- **Character limits.** PR #241 removed both limits from the protocol draft while this run was under way. This run was frozen and generated under the earlier text, which `PROTOCOL.md` keeps because its hash is in `freeze.json`. Neither limit had any effect: the longest answer has 1,197 characters of 3,200 allowed, the longest packet 2,258 of 6,000, and nothing was cut. The writing prompt did state the limit, which may still have shortened answers. `PROTOCOL_UNCAPPED.md` holds the amended text for later runs.
- G07 free: the answer had extra keys in its forecast and failed the format check three times. The keys were removed, the rest is unchanged, and the original is in `responses/G07_free_as_written.json`.
- G08 hypogen: the collecting agent listed the names in the work folder, which its rules forbid. The names are opaque and it reports opening nothing else.
- Four writing agents started a few minutes later than the rest because of a limit on parallel agents.

## Still to come

`settle.py` scores the forecasts from `outcomes.json`. Growth is measured against the year-earlier revenue that every arm was shown. That matters for SKF and Del Monte, which have divestments and may restate it; the choice was made before any of these quarters was reported. Expected reports: January to March 2027.
