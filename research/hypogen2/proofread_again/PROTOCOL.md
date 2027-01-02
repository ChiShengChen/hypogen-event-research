# Second test of the last look, on fresh events

Written 2026-12-22, after the first test (`../proofread`) failed its third condition. Frozen with code hashes and inputs before the first call.

## Why there is a second test

The first version of the pass corrected 67 passages in 27 of 31 briefs. Both judges preferred the new wording in 66 of them, but auditors who read the whole briefs confirmed six material errors with the pass and six without. The rule asked for three fewer, so that version stays out of `main`.

Afterwards each of the 67 passages was read on its own, in one wording only (`../proofread/reread.json`). A confirmed material error was in **32 old and 10 new wordings**. The ten had mostly two causes:

- **An extreme taken for a condition.** The pass was given the assumptions that meet in the lowest result, and wrote that a result turns negative "only if all five hold", where two are enough.
- **Half a correction.** One passage was corrected on the strength of another whose correction the program had refused.

## What changed in the pass

1. The program works out, for zero and for every limit that the text sets within an estimate's range, the smallest groups of assumptions that take the result across it, and how far each has to go.
2. A correction names the passages that have to change with it. If one of them is refused, so is the correction.
3. The program recognises more calculations that are written out in words ("5% of 25,604", "700 × 0.6 to 0.83", a change of unit), so fewer sound corrections are refused.
4. The instruction explains the difference between an extreme and a condition, with one example, and asks for a second reading of each corrected passage.

It was tried on 21 briefs of the first test. A stricter instruction was tried first and dropped, because it added remarks to passages that were not wrong.

## Material

23 recorded events that were not used for any long brief before:

- twelve of `../collection_value`, each with two recorded searches: the first gives the draft, the second the rewrite;
- eleven of `../native_first`: earnings releases with 10 to 12 reported metrics each and no second search, so there is one brief, as when the product's second search finds nothing. The twelfth, onsemi, is left out because the example brief in `../deep_brief` is about it.

Every text is new. No web access is needed. Every model call is answered by a Claude agent and passed through the product code: `sonnet` writes and checks, `opus` reads and verifies. One answer per call, no redraws.

| Version | What it is |
|---|---|
| **current** | the brief as `main` at `8c2d2d1` ends it |
| **checked** | the same brief after the pass |

## The measure

Each changed passage is read in **one wording only**, inside its brief, by a reader who is not told that there is another. The two wordings of an event go to different readers. A reader gets the evidence, the worked-out estimates and the whole brief, and lists what is wrong with the passage. Another agent marks each listed error `material`, `minor` or `rejected`. What counts is the number of passages with at least one confirmed material error. Outside these passages the two versions are identical, so this is the whole difference between them.

This replaces both measures of the first test, because neither found the errors that matter here:

- The auditors of whole briefs listed 3 of the 32 old and 3 of the 10 new wordings with a confirmed material error.
- The pair judges preferred the new wording in all ten cases in which it was wrong.

The readers do not get the crossing points that the pass was given, so they have to work them out themselves.

## Decision rule

The pass is recommended for merging only if all three hold:

- the new wordings have at least three fewer passages with a confirmed material error, which is the condition the first version failed, on this measure;
- they have at most a quarter as many as the old wordings;
- at most one changed passage in twenty has a confirmed material error in the new wording and none in the old.

On this measure the first version, with 10 against 32, would have met the first and third conditions and failed the second. The bar is set above it on purpose.

There is no third attempt. If the rule is not met, the pass stays out of `main` and both results are recorded.

## Known weaknesses

- The new measure was chosen after seeing the first result. It is stricter on new wordings, but it is not the one fixed before the first test.
- The same kind of model writes, checks, reads and verifies. A blind spot they share stays unseen.
- A reader knows which passages to look at, so it finds more than a reader of the whole brief would. The rates are not error rates of whole briefs.
- Errors that the pass did not notice are in neither count.
- One brief and one check per event. Claude agents stand in for Codex. No estimate is scored against what happens later.
- I had seen the evidence of these events in earlier tests of other parts, but no long brief on them.

## Size

About 70 agent calls: 35 briefs, 23 checks, 9 for reading, 4 for verifying.
