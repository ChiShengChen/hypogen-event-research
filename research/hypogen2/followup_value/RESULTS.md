# Follow-up test: results

Run on 2026-12-22. Protocol in `PROTOCOL.md`, frozen and pushed (`e31a7a5`) before the first model call. All generations were committed before judging (`cards.json`, `runs.json`); decoded votes, audits and ratings are in `summary.json`.

## Outcome

**By the rules fixed in advance, neither follow-up nor its search switch is recommended as a default.** Search won its comparisons by the required margin but failed the second condition, no more confirmed errors: 2 against 0 without follow-up and 1 without search. The feature stays optional and off by default.

The preferences themselves are clear on one point: **a follow-up is worth more with search than without it.**

| Pair, twelve events | First preferred | Second preferred | Undecided | Sign test |
|---|---|---|---|---|
| ask vs none | 4 | **8** | 0 | p = 0.39 |
| search vs ask | **12** | 0 | 0 | p < 0.001 |
| search vs none | **8** | 3 | 1 | p = 0.23 |

| | none | ask | search |
|---|---|---|---|
| Final hypotheses | 48 | 48 | 48 |
| Hypotheses with an error confirmed by both auditors | 0 | 1 | 2 |
| Hypotheses flagged by at least one auditor | 0 | 1 | 5 |
| Follow-ups rated | none | 45 | 46 |
| Both raters: new or sharper (same label) | | 24 | 32 |
| Both raters: restated | | 5 | 5 |
| Both raters: worse | | 8 | 4 |
| Model calls per event | 1 | 9 | 12.8 |

All 48 questions chose to check something now; none chose to wait or stop. Searching found 73 usable sources, and the new hypotheses cite 70. All 24 sampled source claims were supported on the page. Two branches stopped because the search returned nothing. In the ask arm three follow-ups produced no usable hypothesis.

## Reading it

- **Without search, follow-up did not help.** The fan-out hypotheses were preferred in 8 of 12 events. That is within chance, but there is no sign of a benefit for eight more calls.
- **It mostly does not reword.** The earlier concern that repeated reasoning over the same material only rephrases it is not supported: 5 of 45 were rated restated by both. The more frequent failure is a hypothesis that is weaker than the one it replaces (8 of 45).
- **Search changes the content.** Judges mostly cite baselines that the starting material lacked: the year-earlier quarter, the size of a guidance range, the payment conditions in an exhibit.
- **Search against no follow-up is suggestive only.** Eight to three arises by chance about 23% of the time.
- **Judges often object to predictions that something will not be disclosed.** The topic comes up in 14 of 24 votes on ask vs none. A rough text match finds such predictions in every arm (8, 9 and 11 of 48), so this is a weakness of the hypothesis prompt, not only of follow-up.
- **The confirmed errors are real.** I checked them against the evidence. In both search cases the card calls something missing that a found source states: Del Monte's first-quarter banana sales (G07) and Novavax's milestone caps per field (G11). The ask error is one of rounding (G10). With more material there is more to overlook, and an arm with more evidence also gives auditors more to compare.

## Limits

- One round, twelve events, one generation per call. These events were also used to choose the collector.
- Generator, auditors, raters and judges are Claude models. Nothing is scored against what later happened.
- In `search vs ask` the longer set won 11 of 12, although cards were only about 5% longer on average. In `ask vs none` the longer set won 4 of 12, so length alone does not decide.
- Claude agents replaced Codex. No source was rejected by the gates, so they made no difference here. The cutoff was the end of the day, so same-day sources were allowed, unlike in production.
- The questions of one event were searched for by one agent, which could reuse a page across questions. In production each question has its own call.
- The auditors' and judges' files are one long line. The agents were told to print them in slices, an instruction not in the frozen task text. One auditor also listed the work folder and opened the file with its own row ids, against its rules; it holds no arm names.

## Next

1. Tell the hypothesis prompt not to predict non-disclosure or results that follow from arithmetic.
2. When search returns material, have the draft check each item it calls missing against the evidence.
3. Repeat search vs none on new events. Recommend the switch only if the lead holds and confirmed errors do not exceed those without follow-up.
