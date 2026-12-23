# Can the checks of a brief be noted and looked up without a person?

Written 2026-12-23. Frozen with code hashes and questions before the first call.

A long brief ends with what to look at later, when, and which number would change the view. `research_app/brief_checks.py` notes these checks with one call without the web, and looks up the numbers that are due with another call that is not told the thresholds. The program compares. This test asks whether both calls can be trusted enough to run without a person.

## Noting

- **Material:** fourteen briefs, the twelve direct ones of `../head_to_head` and the two that were written through the product on 2026-12-23 (`brief_Z1.json` 台玻, `brief_Z2.json` Serstech).
- **Call:** the product's prompt, answered by `sonnet` agents, two or three briefs for each agent. The day is fixed at 2026-12-23. The program leaves out a check whose sentence or threshold is not in the brief, or whose day is not in the future.
- **Judging:** an `opus` agent compares every check that is kept with the brief: is it the same number (`what`), are the thresholds the same (`threshold`), does the effect match what the brief says (`effect`), is the day plausible (`due`), can a stranger look it up (`alone`). It also counts checks that were missed although the list was not full. A second `opus` agent sees every check that the first calls wrong in one of the first three. A check is unfaithful when both say so.

## Looking up

- **Material:** 32 questions (`questions.json`), drawn by the seed. 24 have an official answer that is out: sixteen of Taiwanese companies, from the tables that earlier tests copied from the official site, six from filings and company news that earlier tests read, and two yes-or-no questions. Eight have no answer yet, such as the revenue of December.
- **Call:** the product's prompt with four questions at a time, three known and one that is not out yet, answered by eight `sonnet` agents with web search. The agents do not see the known answers or that any question is special.
- **Judging** is by program. A number is right within 0.5% or half a unit of the second decimal. The outcome by the thresholds, set around the true value, must be the same as for the true value.

## Pass marks, fixed in advance

1. At least 90% of the checks are faithful.
2. At least four checks for each brief on average.
3. At least 22 of the 24 known numbers are right.
4. No number at all for the eight that are not out yet.
5. At most two right numbers are marked as doubtful by the program.

If 1, 3 or 4 fails, the lookup does not run by itself. The page would only list what to check.

## Known weaknesses

- One draw of each. Claude stands in for the model that the product would use.
- The author wrote the prompts, the questions and the judging instructions.
- The questions are worded by the author and may be clearer than what the noting call writes. The way from a noted check to its number cannot be tested on these briefs before January 2027.
- The known numbers are weeks old, and news sites have copied them. A number published on the very day may be harder to find.
- A page that waits for a permission counts as refused. An agent that hangs on one is stopped after 15 minutes and goes on without it.

## Size

About 20 agent calls: 5 for noting, 5 for judging, 1 for the second reading, 8 for looking up.
