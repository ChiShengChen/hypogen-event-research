# Restarts and departures from the protocol, written down as they happen

## 2026-12-23 20:25, one collection of the pipeline waited for a permission

The agent that collects for Y05 崑鼎 and Y06 茂生農經 (`cdc9a965569`) hung on a page of the company (`https://www.ecove.com/?L=CH&C=6110`) that waited for a permission. It was stopped after 16 minutes and goes on from where it was, with that page counted as refused, as the protocol says.

## 2026-12-23 20:41, old copies of two official tables, as in the last test

The page reader served the short table of margins of listed companies in its state of 17 October, with the half-year, and an error page for the one of over-the-counter companies. One copying agent failed its check for that reason, the other reported that the page was an error page.

- Both tasks were started again at once and got the same old copies, because the page reader keeps a page for 15 minutes. They are started a third time after that, before any draft of a Taiwanese event exists.
- Two sets of draft tasks were written from the old copies in between. Those of the six Taiwanese events were deleted before any was started. Those of the six foreign events hold no official table, so nothing in them depends on this, and they went on.
- 20:51: the third time the table of listed companies was current. The one of over-the-counter companies (`t187ap17_O`) was still the error page, also in one more request at 20:51, a copy that the page reader had stored on 14 November. The test goes on without it. So for Y04 家登, Y05 崑鼎 and Y06 茂生農經 the program gets revenue, operating income and earnings per share, and no gross margin. This is a disadvantage of the pipeline that the product would only have if the official site refused it too.

## 2026-12-23 20:49, three direct briefs were not finished after 30 minutes

Y09 artec (`oec501c7140`), Y10 Serstech (`o66e4a8604f`) and Y11 Core & Main (`o4c7bd3596a`) were stopped and go on from where they were, with a page that waited for a permission counted as refused.

- All three finished. Y09 had three pages of `finanznachrichten.de` open at once and counted all three as refused, Y10 a report of the company at `ml-eu.globenewswire.com`, Y11 an article at `naw.org`. None of the agents could tell whether the page had really waited for a permission.
- The four longest searches of the pipeline (Y07 to Y10) took 11 to 13 minutes, partly because they waited for permissions too. None reached the limit.

## Small things

- Choosing the events: two of the choosers went over their search budget (Europe, slot 3, and over-the-counter Taiwan, slot 2). Neither of those two picks is among the twelve events.
- 21:05, the last check of one event (`lde528cccba`) also ran `cat` on the format file of its own task, with the output thrown away. The file holds the schema and no other answer.
- 21:03 to 21:05: all twelve briefs of the pipeline are final, nothing was left out. The judges start only after this file, `briefs.json` and `private.json` are on GitHub.
- 21:15, one of the eight readers (`z7ca3f12f82`) listed the first fifty or so entries of the work folder, names and sizes only, before it had read its task, which forbids that. The names are hashes and say nothing about the arms. It opened no other file.
