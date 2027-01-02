# How the twelve events were collected and checked

Collected 2026-12-22 (Taipei). No outcome or later news was gathered for any event.

## Selection

An agent with web search and fetch tools was given twelve fixed industry slots and told to take the first qualifying announcement it found for each, published between 2026-09-01 and 2026-12-21: a discrete business event announced by the company itself, on the issuer's site, a press-release wire or an SEC filing. Routine earnings, dividends and appointments were excluded, as were the 48 issuers used in the earlier blind pilots and a list of heavily studied names. It collected 16 records (12 plus 4 spares). Slots 1 to 12 were used as collected; no spare was needed. The four spares (Merit Medical, Ashland, Choice Hotels, Visa/PriceSmart) are not part of this run.

## Checks

1. **Collector**: fetched each source twice with differently worded requests and kept an excerpt only when both returned the same wording.
2. **Independent auditor**: a second agent re-fetched all 16 sources and checked headline, date, excerpt, source type and that the one-line event summary added no facts. All 16 passed all five checks.
3. **Rendered page**: I opened four sources in a browser and found the excerpt in the page text: C02 (RTX), C06 (Vistra), C07 (Alamo Group), C10 (Hormel Foods). These carry `quote_kind: verbatim_fragment_rendered_page`.

Limits: checks 1 and 2 used a fetch tool that returns a small model's reading of the page, sometimes from a stored copy, and the auditor's question contained the excerpt, which can bias it toward agreeing. The eight events checked only that way carry `quote_kind: verbatim_fragment_two_fetch_passes`. For C02 the collected fragment was the tail of a sentence; the full sentence was taken from the rendered page.

The C07 source also gives a US-dollar equivalent of the £120 million price. The excerpt shown to the models contains only the sterling figure.

## Novelty

None of the twelve issuers was a target in the four earlier blind pilots (48 events); `dedup.json` records the check. A whole-word search of the rest of the repository finds four of the issuer names in other datasets: Freshworks (11 text files, the guidance-table benchmark), Dana Incorporated (7, forecasting inputs), RTX (4, forecasting slates) and First Mid Bancshares (1, a cohort list). None of the event-specific names (Torii, Air Europa, Econ Engineering, Brakebush, X-energy, Sinclair, Nxera, the First Choice Plan, the 277,117 square feet) occurs anywhere else in the repository. An earlier judging round mentions Infineon, but for a different event (SkyWater buying Infineon's Austin fab).

The events are recent but not all later than the models' knowledge. The agents used report a knowledge cutoff of October 2026 from their own system prompts. Seven events are dated 2026-09-30 to 2026-10-29 (C01, C02, C03, C05, C07, C08, C10); five are dated 2026-11-02 to 2026-12-21 (C04, C06, C09, C11, C12).
