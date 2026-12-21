# Native-first: results

Run on 2026-12-22. Protocol in `PROTOCOL.md`; decoded audits and votes in `summary.json`. Generator `sonnet`, auditors and judges `opus` (agent aliases).

## Outcome

**The check did not meet the decision rule fixed in advance.** It had to leave fewer confirmed errors than the model's own re-check. It left one; the re-check left none. The drafts held only two confirmed errors in twelve cards, which the protocol defined as "nothing to correct".

| Twelve events | native (draft) | self (re-check) | check (Hypogen findings) |
|---|---|---|---|
| Errors listed by both auditors | 2 | 0 | 1 |
| Errors listed by one auditor only | 1 | 1 | 0 |

- **D02, D05 (both auditors):** total debt called 總負債 (total liabilities). The checker reads figures, not labels, so it flagged neither. `self` fixed both; `check` fixed D05 and kept D02.
- **D06 (one auditor):** growth of 20.65% written as 20.7% instead of 20.6%. Recomputed here: the auditor is right. The checker flagged it and `check` fixed it; `self` missed it.

Counting D06 as an error gives 3, 1 and 1.

## The checker's flags

65 findings on 12 drafts: 54 `derived`, 11 `figure`. One pointed at an audited error (D06). The others were calculations that the auditors accepted. No draft cited a missing evidence id or misquoted. So the checker caught one of three errors, at 64 flags that needed no correction.

## Preference (secondary)

| Pair | Judged | check preferred | other preferred | Undecided |
|---|---|---|---|---|
| check vs native | 10 | 5 | 0 | 5 |
| check vs self | 11 | 3 | 1 | 7 |

D10 is the same in all arms, and D12's check card is its draft. This is the first run in which a card that Hypogen touched is preferred to the direct one in any event. It does not show that the check helps: `native` had one call fewer, and against `self`, which spent the same call, most pairs are undecided. The reasons given are mostly clearer labels and one added comparison, which follow from the findings asking the model to state its calculations.

## What this says

- With twelve figure-rich packets, the model made three small slips in cards that contain dozens of calculations. In 60 earlier cards on thin packets, no invented figure was found.
- The errors that remain are mainly wrong labels, which a figure check cannot see.
- A plain "check your card" request did as well as the checker.

## Departures from the protocol text

- Revision, audit and judging agents received the standard wrapper through a `.task` file instead of inline. Same text, same for both revision arms.
- `validate_audit.py`, a format check for audit answers, was written after the freeze. It does not look at content.

## Limits

Twelve events, one draft each, one model family for writing, auditing and judging, no human rating. Two errors against none is too few to rank `self` above `check`. The input figures were read by a fetch tool and re-checked by a second agent (130 facts, one corrected), not compared with raw filings.
