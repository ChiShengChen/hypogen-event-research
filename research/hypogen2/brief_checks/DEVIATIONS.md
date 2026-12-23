# Departures from the protocol, written down as they happen

## 2026-12-23 23:26, the noting call was changed after its first run and run again

The first run (`first_noting/`) wrote 112 checks. The program kept 96 and left out 16, before any judge had seen them. Reading these showed that the rule was wrong, not the checks: a check with two or three thresholds often takes them from different places in the brief, and one sentence for the whole check could not hold them all. Others used 0 for "turns positive" or 50 for "half". Among the 16 were the most telling checks of two briefs, the fourth-quarter sales of Serstech and the margin of NGK's division.

- Every threshold now comes with its own sentence. A threshold that is not in it is dropped alone, and the check stays while one threshold is left. 0, 一半 and 六成 count as stated when the sentence is in the brief.
- The code was frozen again and all fourteen briefs were noted again. The judges see only this second run. They were not started before.
- The change was made with the fourteen briefs in view, so the share that the program leaves out is no clean measurement. The judges' verdict on the kept checks is.
- **The lookup was finished by then and was not touched.** Its prompt is the same, and `run.py summarize` treats the saved answers with the code as it is now.

## 2026-12-23 23:45, three rules of the program were changed after the judging

Neither prompt changed, so the answers of the models stand as they were judged. What the program does with them is different from the tested code (`04eb8b4`) in three ways:

- **"It did not happen" is looked up twice.** Three of the six wrong days are yes-or-no questions set to the day after the deadline, while the report that shows the answer comes weeks later. The lookup prompt then says to answer 0, so such a check could be settled too early. The first "no" now only shows on the page, and the program asks again after 100 days.
- **Of two thresholds in the same direction the further one decides.** A brief often says "20 supports, 25 is the upside scenario". The tested rule put "supports" above "other" and would have called 26 a support. Found by reading `noted.json` after the judging. It matters for 8 of the 112 checks (`further_threshold_matters` in `summary.json`).
- The page marks the thresholds that are met and shows the brief's own sentence for each check.

`run.py summarize` runs the saved answers through the present code. One of the 24 known questions has the answer "no". It counts as right, because the call found it, and as held for a second look, because the present code does not settle it at once. With the tested code all 24 outcomes were right at once. This was run again in a separate working copy of `f4f10d2`, which has that code and the saved answers. `run.py` got a few lines that count both changes; what it did before is the same.

These rules have unit tests. How often they help or harm on real checks is not measured.
