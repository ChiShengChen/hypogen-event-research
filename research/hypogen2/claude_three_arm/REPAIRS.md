# What this branch repairs, and what it does not

Three problems were carried over from the earlier pilots: P05 (a zero threshold rejected as an unsupported figure), Q10 (「146 億美元」 rejected although the excerpt says "$14.6 billion"), and checks whose data is not public or does not separate the explanations.

## The final rules

**Zero conditions** (`auto_questions._zero_condition_field`). In `expected`, `alternative` and `profit_flip`, 「> 0 美元」 or 「利差 <= 0 個百分點」 is read as a sign boundary and needs no citation. This applies only if the field holds nothing else that could be a figure: no digit or numeral in any script, no ratio word, no second direction. A closed list of ordinary words that contain a numeral (一年內, 損益兩平, 第一) is exempt.

**Restated amounts** (`money_units.py`). A plainly written amount with a scale is matched exactly, within one currency, against the cited excerpt. Excerpts and card sentences about a change, a profit or a loss are excluded. If the excerpt has a bare "$" and the card says 美元, the match is accepted as an assumption, the card carries a notice, and it is refused when anything visible hints at another currency.

`main`'s number parser and literal comparison are unchanged. What the two rules do not recognise is judged as before. `ZERO_CONDITIONS`, `RESTATE_AMOUNTS` and `ASSUME_USD_FOR_BARE_DOLLAR` switch them off.

**Checkability.** `thin_observable` marks checks that only record an occurrence, a date or a count, loses ties to other candidates, and adds a notice. It does not reject. Nobody verified that the proposed sources exist. The measured commit also added generation guidance, `CHECK_DESIGN_PROMPT`, asking for a publicly recorded observation that differs between the explanations. It did not improve the preference result (`RESULTS.md`) and was removed after the run, so the generation prompt is `main`'s again.

## Review history

The first versions were too permissive. Agents that had not written the code were asked to make the screen accept an unsupported figure, in three rounds (six passes).

| Version | Outcome |
|---|---|
| Measured commit (used in the blind test) | Broken: accepted unrelated quantities, misread scales, borrowed the zero's unit |
| First hardening | Broken: currency codes, numeral tails, direction reversed |
| Rebuilt as a separate step beside `main`'s parser | Broken: ordinary-word exemptions, currency next to Chinese text, decimal marks, footnotes |
| Final | Accepts none of the false claims found in the three rounds |

Of the 575 review cases, `main` rejects 554. The measured commit accepts 280 of those; the final code accepts 15, each a correct restatement, a pure zero condition or a flagged assumption. 514 cases are regression tests in `tests/test_numeric_screen_review.py`; 40 correct or arguable restatements that the final code still rejects are left out, so that a later relaxation is not blocked by them.

**The final version has not had an independent review round of its own.** Each earlier round found something, so another probably would too. The word list for zero conditions was added after round three and is covered only by the author's tests.

## Effect on saved candidates

146 candidates from the four Astra pilots and this run; numeric and citation rejections:

| `main` | Measured commit | Final |
|---|---|---|
| 47 | 31 | 27 |

Every candidate that `main` or the measured commit accepts is still accepted. P05 and Q10 both pass.

## Still rejected

- Thresholds chosen by the model without a source (10 倍, 20%, 50%). Intended.
- Candidates that cite no excerpt (9 in this run).
- Correct amounts in forms that are not read: "US$100M", a bare "$" in the card (「$25百萬」), an amount without a currency (「2,500萬」), Chinese-numeral or compound amounts (「3億5,000萬美元」), per-share prices, ranges, and any amount of change, profit or loss.

## Weaknesses that were already on `main`

`main` reads only Arabic digits followed by a known unit. Chinese-numeral figures (「提高一成」), ratio words and numbers without a unit pass it in every field, cited or not. A literal match does not check direction: a cited loss of US$500 million supports a card that states the amount as a level. This branch leaves both as they are.

## A note on comparing versions

Loading several source trees in one Python process gives wrong verdicts, because imports made inside functions pick up the tree loaded last. All numbers here come from one process per tree.
