# Results: asking the same model directly is better, in all twelve events

2026-12-23. Protocol frozen at `d3bd9a8`, briefs committed at `60e0fe5` before judging. The numbers in the first table come from `summary.json`, which `run.py summarize` works out again from this folder, except the tokens, which come from `usage.tsv`.

**By the decision rule, asking directly is better.** The judges preferred the direct brief in every event, in both orders, so in all 24 votes. The rule asked for a lead of five. If both arms were equally good, a result this one-sided would come up once in about 2,000 such tests.

| | pipeline | direct |
|---|---|---|
| **Preferred by the judges** | **0** | **12** |
| – six Taiwanese events | 0 | 6 |
| – six events abroad | 0 | 6 |
| Passages read / with a confirmed material error / minor only | 120 / 0 / 3 | 120 / 0 / 4 |
| Cited sources opened again / with a statement that the page contradicts | 24 / 5 | 24 / 2 |
| Works out the effect on profit with the company's own figures | 10 | 10 |
| **Names a supplier, customer or rival that the announcement does not, with a source and an effect** | **3** | **11** |
| Gives a threshold with a place and a time | 12 | 12 |
| Faces a published fact against its thesis | 11 | 12 |
| Characters of a brief | 10,542 | 8,811 |
| Sources of a brief | 17.6 | 20.6 |
| Model calls of the product | 174 | 12 |
| Tokens of the agents | 6.4 million | 1.7 million |

- The two readers agreed on 94 of 96 answers to the four questions. A question counts for a brief when both say yes.
- The shorter brief won eleven times, so length is not the reason.
- The tokens leave out the copying of official tables, which the program does without a model. They are only a rough guide, because every agent starts with the same fixed load.

## The errors do not decide it

No passage of either arm has a material error. Of the eight statements that a page contradicts, six in the pipeline and two in the direct briefs, only one is an amount: the pipeline books ¥350 billion of NGK's plan as strategic investment, while the plan has it for that and for shareholder returns together. The others are descriptions, such as a trade named wrongly or a list with one company too many. The pipeline's summaries also say more: 325 statements were compared there and 214 in the direct arm. The pipeline has three more sources with an error, and the rule would have allowed it two.

## Why the pipeline loses

This is a reading of the 24 reasons by someone who knew the arms.

**1. It may not open the pages that matter.** The pipeline reads the company's own site, the exchanges, SEC and three news wires. Of the 247 sources of the direct briefs, 207 are outside that list, and so are the addresses of eleven of the twelve events. In eleven events both judges name a fact that the pipeline did not have, in Y09 only an exchange rate. Each time the direct brief had at least part of it from a site outside the list.

| | What the pipeline had of the announcement | What decided, by both judges | Where the direct brief found it |
|---|---|---|---|
| Y01 強盛新 sells its dyeing subsidiary | the headline | the subsidiary's loss, larger than the operating loss of the group; a lease signed the same day | newspaper, notes on an investor call |
| Y02 台玻 adds furnaces | the headline | which product the money is for, the start in 2028, the profit of the glass-fibre division | business press, notes on a call |
| Y03 台亞's subsidiary sells land | the headline | the purpose and the expected gain of NT$3 to 60 million, both in the announcement | the announcement in a news service |
| Y04 家登 builds a plant | the terms | what the building is for | newspaper on the groundbreaking |
| Y05 崑鼎 buys shares in 榮鼎 | the terms | the plant is a concession that ends in 2043 and stood still in 2026 | report of another shareholder, newspapers |
| Y06 茂生農經 buys a farm | the headline | it is for pigs, hence heads, price and cost per head | the announcement in a news service |
| Y07 NGK expands | the terms | the company's return threshold, rivals' expansion, profit in the last downturn | NGK's own files, press on rivals |
| Y08 지엠비코리아 wins a contract | the headline | customer, product and period, all in the filing | news site that repeats the filing |
| Y09 artec wins an order | the terms | the profit of this order alone, worked out with a sourced exchange rate | Bank of Italy (the rate) |
| Y10 Serstech wins an order | the terms | no missing fact: the direct brief turns the order into gross profit and break-even sales | – |
| Y11 Core & Main buys Harrington | the terms | the timetable of the synergies and the added depreciation and amortization | transcript and summary of the calls |
| Y12 NeoVolta sells battery packs | the terms | the US production tax credit, and reports that the customer supplies the cells | US Code, tax adviser, trade press |

**2. Its text goes to side matters.** Five of the 24 reasons, on four events, say that the pipeline spends space on things loosely tied to the event. Two of them name the third quarter. The question on the latest quarter, added in the last round, may push in that direction: lines that mention that quarter make up 14% of the pipeline's text on the six Taiwanese events and 6% of the direct text.

**3. It does not open with an answer.** The direct briefs start with a list of conclusions. The pipeline starts with a question and then a long list of figures with a label on each. No judge names this. It is an observation of the author.

## Is the missing announcement the whole reason?

No. In five events the pipeline worked from the headline alone (Y01, Y02, Y03, Y06, Y08), because the test hands both arms the title and the address and the pipeline may not open the address. A user who pastes the whole announcement would avoid that. **In the other seven it had the terms, and it lost those 7 to 0 as well.** Seven alone would still meet the rule.

## What the pipeline did better

The judges praise it for what it took out of official documents: the loss of 台亞's silicon carbide subsidiary, the target's profit for nine months in 崑鼎, the cash bridge of Serstech, the falling margin of Core & Main, the loan terms and dilution of NeoVolta. That never turned a vote.

## What this says about the earlier tests

All tests since the long brief exists compared one version of the pipeline with another. Their results hold for that comparison. None of them asked whether the pipeline is worth having, and this one says that in its present form it is not. The short cards had lost to the direct request too, 0 to 9 (`claude_three_arm/RESULTS.md`), so the question should have been asked again much earlier.

## Recommendation

**Write the long brief with the direct request** (`direct.txt`) and stop improving the pipeline.

- Opening the pipeline to news and to the address of the event would remove the first reason. It would need another test, and even a draw would cost about four times the tokens and fourteen times the calls.
- Worth keeping is what needs no model: the official tables of Taiwanese companies and the product revenue from SEC filings as input, and the marks on figures without a source. Whether they help the direct request is not tested. Both arms worked out the effect on profit equally often.

## What to watch with the direct request

- **Its sources are weaker.** Eleven of its 247 sources, with 57 of 798 citations, come from one site with notes on investor calls, and the briefs themselves call several of these summaries made by AI. The loss of the dyeing subsidiary, which decided Y01, comes from there and was not compared with the company's report.
- Only two sources of each brief were opened again, 24 of 247. An invented summary among the others would not have been seen.
- The brief depends on one long call. If it fails, there is nothing to fall back on.

## Handicaps

- **Of the pipeline:** the headline alone in five events; no gross margin for Y04, Y05 and Y06, because the table of over-the-counter companies could not be read; the step with SEC product revenue left out for Y11 and Y12.
- **Of the direct arm:** Y09, Y10 and Y11 were stopped after 30 minutes and went on without five pages.
- The author of the test wrote the pipeline and also the direct prompt. The prompt profits from what the earlier tests taught about a useful brief. Someone who types one line would get less.

## Not checked

- **No run with Codex.** Claude stood in for it in both arms. Its web search may find other pages, and its briefs may be shorter.
- Whether a pipeline with open sources would catch up.
- The judges are Claude models, as is the writer. They measure usefulness, not truth. Nothing is scored against what happens later.

## Deviations

[DEVIATIONS.md](DEVIATIONS.md) was written as they happened: pages that waited for a permission, old copies of two official tables, and small breaches of the rules by single agents. None favours the direct arm by more than what is listed under handicaps.

## Cost

124 agent calls: 8 for the events, 69 for the pipeline (6 for collecting, 7 for copying rows, 12 drafts, 8 for the questions, 12 for second searches, 12 rewrites, 12 last checks), 12 direct briefs, 8 for judging, 8 for the four questions, 8 for the passages, 3 for verifying, 8 for opening sources again. The rehearsal took one more.
