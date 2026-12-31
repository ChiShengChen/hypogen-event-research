# Independent negation and P05 checks

This prototype compares only whole, single, Chinese source and baseline strings with identical explicitly written year or year-and-quarter, metric, and numeric amount, and opposing `不是`/`是`. It does not infer a reporting period from a source timestamp, make claims about publication time, convert currencies or scales, or treat a multi-clause excerpt as an unqualified denial. Identical textual period and metric still do not prove economic definitions or accounting basis match. The prototype is not a general contradiction verifier.

On #263 head, the following cited source and candidate baseline produce `rejection(...) is None`: `The company reported revenue was not $14.6 billion.` / `營收為146億美元。` The existing screen notes that bare `$` was assumed to mean USD, but does not identify English `not`. The prototype intentionally leaves this unhandled.

On #263 head, `雙方宣布合作。` as the sole source and `profit_flip='>0美元時，公司具有獨占地位。'` also produce `rejection(...) is None` while disabling `ZERO_CONDITIONS` rejects the zero amount. The unsupported assertion is not a number and the numeric screen does not validate general semantic grounding. The prototype does not repair this P05 limitation.

Cases supplied by the independent reviewer involving conditional clauses, multi-year passages and comma-separated descriptions remain unhandled; they are not silently interpreted as positive or negative findings by this added guard. Other existing validators may still independently reject candidates.
