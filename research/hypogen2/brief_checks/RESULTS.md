# Results: the checks of a brief can be noted and looked up without a person

2026-12-23. Protocol and questions frozen at `4dc51ca` before the first call, the code again at `04eb8b4` before the second noting run. The numbers come from `summary.json`, which `python3 run.py summarize` works out again from this folder.

**All five pass marks hold, so the lookup runs by itself.** The first one holds only just.

| Pass mark, fixed in advance | Needed | Result |
|---|---|---|
| Checks that say what the brief says | 90% | **102 of 112 (91.1%)** |
| Checks for each brief | 4 | 8, for all 14 briefs |
| Known numbers found right | 22 of 24 | **24** |
| Numbers given for what is not published yet | 0 of 8 | 0 |
| Right numbers doubted by the program | 2 at most | 0 |

- 112 checks are a small sample: the true share of faithful checks may be anywhere from 84% to 95%. For the lookup, 24 of 24 is compatible with a true share as low as 86%.
- The second reader agreed with the first on all ten checks that are called unfaithful.
- Every list came back full, with eight checks. So the test cannot say whether a check was missed.

## What goes wrong when checks are noted

About one check in eleven does not say quite what the brief says. The ten fall into three groups:

| | Checks | Example |
|---|---|---|
| A word too many, or another number | 4 | The brief says no new order of 8 million or more, the check says no such order from India (Z2-5) |
| A range became one side of it | 3 | The brief says 60 to 80 million supports it, the check says 60 or more (Y05-8) |
| A yes-or-no question that mixes two things | 3 | "Prices stop rising" and "prices fall" in one question, though only a fall disproves the brief (Z1-5) |

The program cannot see these errors, because the sentence and the number are both in the brief. The page therefore shows the sentence next to the thresholds.

**The day is wrong for 6 of the 112.** Five are too early and one too late. A number that is not out yet is simply looked for again. A yes-or-no question was at risk: on the day after the deadline nothing is found, and that counted as "no". Three checks are of this kind. The program now asks a second time after 100 days before a "no" counts.

## What changed after the test

The program now lets the further of two thresholds decide, asks twice before a "no" counts, and marks on the page which thresholds are met. The prompts are the tested ones, word for word. [Why, and what this does to the numbers](DEVIATIONS.md). With the present code 23 of the 24 outcomes come out right at once, and the one "no" waits for its second look.

The noting call was changed once before the judging, after a first run in which the program left out 16 of 112 checks. The same file tells that story.

## Limits

- **The whole way has not been walked.** The lookup was tested with questions worded by the author. The first real checks of these briefs are due in January 2027, five of them. `settle.py` looks them up. It was fixed on 2026-12-24, before any of these numbers was out.
- The known numbers were weeks old and copied by many news sites. A number that came out the same day may be harder to find.
- Claude noted, searched and judged. Nothing here says how well Codex does it.
- The fourteen briefs were in view when the noting call was changed. New briefs may do worse.
- A yes-or-no question is looked at only after its deadline, even when the event happens months before.
- "Supports" means that a number passed a threshold the brief had set itself. It does not mean that the reasoning was right, and a brief can set easy thresholds.

## Cost

24 agent calls: 5 for the first noting run, 5 for the second, 8 lookups, 5 readings and 1 second reading. In the product it is one more call for each brief, without the web, and one with the web for each brief and day on which something is due.
