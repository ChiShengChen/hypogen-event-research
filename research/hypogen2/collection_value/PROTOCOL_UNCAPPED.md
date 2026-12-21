> For later runs. The run in this folder used `PROTOCOL.md`, with character limits that were never reached (see `RESULTS.md`).

# Does collected material improve multi-stance hypotheses?

Draft of 2026-12-22, before any event was chosen or any model call made. Both character limits (6,000 per packet, 3,200 per answer) were removed the same day, before any events or freeze were committed to this repository; the reason is in `../deep_brief/README.md`. A run started under the earlier limits must say so. It is frozen, with events and code hashes, before the first generation.

## Question

Two runs showed that screening and checking a card do not beat a strong model working alone. This run tests what a single call cannot do: find material. It asks two things, in this order.

1. Does collected material give better hypotheses than the headline alone?
2. Does Hypogen's collector give better material than the same model searching freely with the same budget?

The second decides whether the collector is worth keeping. The first alone would only show that search helps.

## Arms

| Arm | Input for writing |
|---|---|
| **headline** | Headline, issuer, date |
| **hypogen** | The same, plus what `discovery.collect` accepts from its three rounds |
| **free** | The same, plus what one agent finds when told only to collect what is useful for the task |

- Search budget for `hypogen` and `free`: 7 searches and 7 page opens per event, the sum of the collector's three rounds.
- Both packets have one format: up to 12 items with URL, publication date and a summary in the agent's own words. There is no limit on their length and nothing is cut. Characters and items per packet are reported for each arm.
- `hypogen` may use only `sec.gov`, the issuer's own domains and the three large newswires. That limit is part of the collector. `free` has none.
- The production trigger is bypassed, because it would collect for almost no event (`FEASIBILITY.md`). Its decision is recorded.
- The cutoff is set at the end of the collection day, for the reason given there.

## Output, the same for every arm

One JSON object, with no limit on length. No arm is told a target length, and `../claude_three_arm/validate.py`, which enforces 3,200 characters, must not be reused unchanged. Answer length is reported for each arm:

- three stances: revenue helped, revenue hurt, no material change. Each has a probability (sum 100), a cause chain that names the product, bottleneck or counterparty, the size of the effect on revenue as a range or "cannot be sized", the observation that would refute it, and source ids;
- a forecast of the issuer's **next reported quarter: revenue growth against the year-earlier quarter**, as 10th, 50th and 90th percentiles.

One generation per arm and event, no redraws. Generator, auditors and judges: agent aliases `sonnet`, `opus`, `opus`.

## Events

Twelve announcements, one per industry slot, dated 2026-12-08 to 2026-12-22, by issuers that report quarterly revenue and are due to report between January and March 2027. Not routine results, dividends or appointments. No issuer from the earlier pilots. First qualifying announcement found in each slot. The last reported quarter's growth is recorded as the baseline for the forecast and shown to every arm.

## Outcomes, fixed in advance

**Now**

1. **Preference (primary for this stage).** hypogen vs free, hypogen vs headline, free vs headline. Each pair judged twice with A and B reversed; a preference needs both orders to agree. Judges see the headline and both answers, with source lists, and no arm names. They are asked which would better help an analyst decide what to check next.
2. **Source audit.** Two claims per packet, drawn at random, are opened at their URL by another agent: supported, contradicted or not found.
3. **Error audit** of every answer against its own packet by two independent auditors, as in `../native_first`.
4. **Reach**: number of named counterparties, products or bottlenecks beyond the headline that carry a source.

**When the quarters are reported (about February to April 2027)**

5. **Forecast score (the final measure).** Mean pinball loss over the three percentiles, per arm, against the baseline that growth stays at the last reported rate. Forecasts are committed to the repository before any of these quarters is reported.

## Decision rules

- **Keep the collector** only if hypogen is preferred to free in at least three more events than the reverse, and its answers have no more confirmed errors.
- **Replace it with a plain search call** if free or hypogen beats headline by that margin but hypogen does not beat free.
- **Stop work on collection** if neither beats headline.
- The forecast score can overturn these when it arrives. With twelve events it is a first entry in a running record, not a verdict: a real but moderate difference would probably not show.

## Known weaknesses

- Without length limits, packets and answers will differ in size between arms, so a preference can partly reflect length. For each pair, report how often the longer answer was preferred, next to the tally.
- Judges come from the generator's model family and may favour answers with more detail, true or not. The error and source audits are there to catch that, and the forecast score does not depend on a judge.
- The searching model is not the one the collector was written for, so a loss for `hypogen` is a loss for its prompts and gates under this model.
- Search results change from day to day. All packets are saved.
- "Revenue growth next quarter" is often unaffected by one announcement. It is used because it can be checked for every issuer.

## Size

About 75 agent calls: 24 for collection, 36 for writing, about 15 for audits and judging, plus event selection.
