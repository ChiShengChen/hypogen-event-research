# Blind human check of Nr4 against the native card: plan

Status: **written 2026-12-13, before the sample and the sides were drawn.** Production stays at #61.

## Why

Every result on Nr4 so far is the preference of two model judges that share one prompt, and Nr4's defect list names what that prompt rewards. PROTOCOL's acceptance gate asks for a blinded human spot-check. This is that check, on the confirmation's primary comparison.

## Sample

- **Comparison:** Nr4 vs N on Terra, the cards the confirmation recorded ([CONFIRM-NR4-RESULTS.md](CONFIRM-NR4-RESULTS.md)).
- **24 of the 48 events:** half of each disclosure group (agreements 6, leadership 6, other disclosures 6, financing 5, transactions 1), drawn at random with the seed `econgen-human-check-nr4-v1` and shown in a random order.
- **Sides:** Nr4 is on side 甲 in 12 pairs and on side 乙 in 12, at random positions.

## What the reviewer sees

One page, [`human-check/review.html`](human-check/review.html), built by `research/human_check.py`:

- the issuer, the filing date and the 8-K excerpt the models saw;
- the two cards, filled fields only, as the judges saw them;
- the judges' question, in the judges' words;
- three choices: 甲, 乙 or a tie, and an optional note.

The page names no arm. Each pair is shown once; a human is not asked to judge the same pair twice with the sides swapped.

## Blinding

The key that maps sides to arms is written outside the repository. Its SHA-256 is committed in `human-check/seal.json` with the sample and the page's hash, so the assignment is fixed before the review. The key is published with the result.

## Scoring

- **Score:** Nr4 chosen 1, tie 0.5, N chosen 0, averaged over the 24 pairs, with a 95% bootstrap interval and an exact sign test.
- **Outcome:**

  | Outcome | Condition |
  |---|---|
  | Supports the judges | the interval lies above 0.5 |
  | Contradicts the judges | the interval lies below 0.5 |
  | Inconclusive | otherwise |
  | Incomplete | fewer than 24 pairs answered; the score on the answered pairs is still reported |

- **Agreement:** for each judge, the number of pairs where the reviewer's outcome equals the judge's outcome on the same event.
- **Also reported:** how often each side was chosen, the time per pair, and every note.

## Limits known in advance

- **One reviewer, who owns the project.** The reviewer has read Nr4 cards from other events and may recognise their shape. This is a check on the judges, not an independent review.
- **Length is visible.** Nr4's card is about half as long again as N's. The question tells the reviewer not to reward it; nothing enforces that.
- **24 pairs.** A true preference near 0.7 would probably come out inconclusive. The check can show a large agreement or a clear disagreement, not a fine one.
- **One comparison.** Nr4 against the production card and against the research-lead call are not reviewed.

```bash
python -m research.human_check build --output <folder that holds fresh-nr4>
python -m research.human_check score --output <folder> --answers human-check-answers.json
python -m pytest -q tests/test_human_check.py
```
