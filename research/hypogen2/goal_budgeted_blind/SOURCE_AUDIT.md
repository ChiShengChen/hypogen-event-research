# Historical event source audit

All 12 are primary issuer announcements; P05 is the issuer 8-K and P11 is an AAON issuer release hosted on PRNewswire. Dates are publication/filing dates, with no subsequent outcomes added. `source_title` and `source_quote` preserve short verbatim excerpts; `event_text` is paraphrase, not a quote. Source titles and fragments should be provided together if they are used as the full information packet. All 12 source pages were opened and source dates and chosen short fragments checked. The partial quote may omit additional facts present in the paraphrase; do not silently give the latter to one system.

The 12 target company names were compared case-insensitively with the source event lists in the last three rounds (8 + 12 + 12); none matched. Fixed-string case-insensitive `rg` checked `/tmp/hypogen-goal-235`, excluding the three trial folders, SVG, HTML and lockfiles. The exact event phrase had zero file hits for every row. This is limited text search and does not establish global novelty or absence from model training. Matching company name alone does not show an event was previously used.

| ID | Issuer | As-of date | Company-name hits | Event-phrase hits |
|---|---|---|---:|---:|
| P01 | Chipotle Mexican Grill | 2025-09-10 | 6 | 0 |
| P02 | Unity Technologies | 2025-02-06 | 0 | 0 |
| P03 | Kinaxis | 2025-04-01 | 0 | 0 |
| P04 | ChargePoint | 2025-05-21 | 1 | 0 |
| P05 | Etsy | 2025-04-22 | 58 | 0 |
| P06 | Micron Technology | 2025-06-12 | 2 | 0 |
| P07 | Beyond Meat | 2025-02-26 | 1 | 0 |
| P08 | Sonos | 2025-02-06 | 2 | 0 |
| P09 | Church & Dwight | 2025-05-12 | 1 | 0 |
| P10 | Chewy | 2025-09-10 | 13 | 0 |
| P11 | AAON | 2025-06-30 | 3 | 0 |
| P12 | Marqeta | 2025-06-12 | 0 | 0 |

P05 is dated April 22, 2025 (8-K filing), although the agreement was entered into April 21. Source URLs, quote fragments, title and publication dates are in events.json; exact terms and matched file paths are in dedup.json. Public material may already occur in model training. Because releases are issuer-supplied, a corporate statement is not proof of its later commercial outcome.
