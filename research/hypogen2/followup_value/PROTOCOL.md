# Does automatic follow-up improve hypotheses, and does searching help it?

Written 2026-12-22 and frozen, with code hashes, before the first model call.

## Question

`main` has an automatic run on the hypothesis tree: fan out into stances, then ask and answer a follow-up question on each branch. PR #246 lets each question be searched for first. Nothing so far shows that either step gives better hypotheses. This run asks:

1. Is a branch's hypothesis better after one follow-up than before it?
2. Is it better still when the question is searched for?

## Arms

| Arm | What the run does |
|---|---|
| **none** | Fan out only (0 rounds) |
| **ask** | One follow-up round from the evidence already in the report |
| **search** | The same round with `public_domains` set, so each question is searched for first |

The product code runs unchanged (`execute_run`). Only the engine is replaced: each model call becomes a file answered by a Claude agent, and the run is replayed from the saved answers. The fan-out and the question asked on each branch are therefore the same answers in every arm. The arms differ only after the question.

Starting reports: the 12 events of `../collection_value`, each with the last reported quarter and the material the three-round collector found there. That is what a V20 report holds since PR #243, so this measures what follow-up adds on top of collection.

- Cutoff: 2026-12-22 23:59:59 UTC. Horizon: 2027-04-30, after every issuer's next report. Domains: the three newswires, `sec.gov` and the issuer's own.
- Search budget per question: two searches and two page opens, as the product's prompt says.
- One generation per call, no redraws. The calls of one stage and event are answered by one agent in one file, each from its own input. Generator, auditors and judges: agent aliases `sonnet`, `opus`, `opus`.

## What is compared

For each event and arm, **the final hypothesis of every branch**: the last one the run kept. A branch that waits, stops, finds no source or yields nothing keeps its fan-out hypothesis. All arms therefore show the same number of cards with the same fields, and a stopped branch gains nothing for its explanation.

## Outcomes, fixed in advance

1. **Preference (primary).** ask vs none, search vs ask, search vs none, per event, judged twice with A and B reversed. A preference needs both orders to agree. The question to judges is which set would better help an analyst decide what to check next and how to change the view.
2. **Error audit.** Two independent auditors check every set against the evidence its arm could see. An error counts when both list it for the same card.
3. **Is it new?** Two raters see the hypothesis before and after a follow-up, without the arm: `new` (another mechanism or a testable prediction the first did not contain), `sharper` (same idea, more precise or better grounded), `restated` (same idea in other words), `worse`.
4. **Source audit.** Two found sources per event, drawn at random, are opened at their URL by another agent.
5. **Counts**: actions chosen, branches stopped and why, sources found, how many the new hypotheses cite, model calls.

## Decision rules

- **Recommend follow-up** if ask or search is preferred to none in at least three more events than the reverse, with no more confirmed errors than none.
- **Recommend the search switch** if search is preferred to ask by that margin, with no more confirmed errors than ask.
- Otherwise the feature stays as it is: optional, off by default, with the result stated in the README.
- If at least half of the ask arm's rated follow-ups are `restated` by both raters, the page should say that follow-up without search mostly rewords.

## Known weaknesses

- Twelve events. A lead of three can easily be chance; the exact two-sided sign test is reported beside every count.
- The events were already used to choose the collector. They were not used to design follow-up, but they are not fresh.
- Judges and raters come from the generator's model family and measure usefulness, not truth. No outcome is scored: the tree gives no forecast that can be settled in one format.
- Claude agents stand in for Codex. The URLs a search returned are reported by the agent, not logged by the tool.
- One round only. Nothing here says what a second or third round adds.
- The cutoff is the end of the day. In production it is the moment of the report, which leaves out same-day sources.

## Size

About 85 agent calls: 60 for generation and search, about 25 for judging and audits.
