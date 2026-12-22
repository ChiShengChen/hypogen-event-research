# Long-brief instruction test: results

Run on 2026-12-22. Protocol in `PROTOCOL.md`, frozen and pushed at `172cd9c` before the first collection. Briefs were committed before judging. Decoded votes and errors are in `summary.json`.

## Outcome

**By the rule fixed in advance, the old instructions stay.** The new ones needed a lead of three events and no more material errors. They have a lead of one, and one material error against none.

| Twelve new events | old | new | Undecided |
|---|---|---|---|
| Preferred in both orders | 4 | 5 | 3 |

Exact two-sided sign test: p = 1.

| | old | new |
|---|---|---|
| Distinct confirmed errors: material | 0 | 1 |
| Distinct confirmed errors: minor | 3 | 5 |
| Characters per brief (min / mean / max) | 5,544 / 6,621 / 8,547 | 5,427 / 6,065 / 7,042 |
| Lines labelled 【推估】 (estimate) | none | 71 |
| Lines labelled 【計算】 (calculation) | 162 | 80 |
| Figures the product's own check leaves open | 66 | 53 |

The auditors listed 14 errors. The verifier confirmed all 14; five repeat the other auditor's finding, which leaves nine. The longer brief won five of the nine decided events.

## Reading it

- **The two ideas did not carry over as a clear gain.** On five questions used over and over they were reported to decide quality. On twelve new events they make no measurable difference.
- **Estimates helped where size was the question.** In H03, H04, H08 and H11 the judges preferred the new brief because it turned the event into an amount: a payback threshold, a coverage ratio, a revenue range, a working-capital need.
- **The old brief won where a test could change the view.** In H01, H02, H09 and H10 judges cite explicit thresholds and a step-by-step chain with breaking points. The new text had cut some wording on both.
- **More estimates, more arithmetic to get wrong.** Three of the six distinct errors in the new briefs are arithmetic, none of the three in the old ones. The material one (H10, Saint-Gobain) subtracts the loss under one lease multiple from the interest saved under another, which turns a range of about -22 to +5 million euros into -21 to +14. I recomputed it.

## What this cannot say

- The new text both added the two ideas and cut other rules, to keep the length down. The run cannot separate the two. The ideas may have helped and the cuts hurt.
- Twelve events, one brief per arm. A moderate difference would not show.
- Generator, judges, auditors and verifier are Claude models; Claude agents stand in for Codex. No outcome is scored.
- The label 【推估】 exists only in the new arm, so judges could tell the two apart, though not which was new.
- One event-choosing agent was interrupted by a restart of the session and resumed from its transcript. This was before the freeze.

## What follows

- Product code is unchanged. The tested text is kept in `new_prompt.txt`; to rerun, check out `172cd9c`, whose `deep_brief.py` contains it.
- Rewording instructions has now failed to give a clear gain, while supplying material did so twice (12 to 0 in `../collection_value` and in `../followup_value`). The next effort should go into data: revenue by product from filing notes, and the knowledge graph.
- If estimates are tried again: add the label to the old text without cutting anything, and have a program evaluate the formulas so that one assumption cannot take two values in one line.
