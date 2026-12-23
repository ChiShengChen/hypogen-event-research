# Departures from the protocol, written down as they happen

## 2026-12-23 23:26, the noting call was changed after its first run and run again

The first run (`first_noting/`) wrote 112 checks. The program kept 96 and left out 16, before any judge had seen them. Reading these showed that the rule was wrong, not the checks: a check with two or three thresholds often takes them from different places in the brief, and one sentence for the whole check could not hold them all. Others used 0 for "turns positive" or 50 for "half". Among the 16 were the most telling checks of two briefs, the fourth-quarter sales of Serstech and the margin of NGK's division.

- Every threshold now comes with its own sentence. A threshold that is not in it is dropped alone, and the check stays while one threshold is left. 0, 一半 and 六成 count as stated when the sentence is in the brief.
- The code was frozen again and all fourteen briefs were noted again. The judges see only this second run. They were not started before.
- The change was made with the fourteen briefs in view, so the share that the program leaves out is no clean measurement. The judges' verdict on the kept checks is.
- **The lookup was finished by then and was not touched.** Its prompt is the same, and `run.py summarize` treats the saved answers with the code as it is now.
