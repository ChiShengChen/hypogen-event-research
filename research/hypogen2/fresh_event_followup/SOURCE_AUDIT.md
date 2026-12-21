# Event source and overlap audit

The source-linked 12 records in `events.json` were selected from issuer announcements (F11 is the issuer's press release filed as an SEC exhibit). `as_of` is the announcement date; no later event outcomes were added. `event_text` is a short factual paraphrase, **not** a quotation. `source_quote` is a short verbatim fragment from the announcement; it is not a complete substitute for a full release, and the scope of the fragment should not be misrepresented as supporting claims it does not contain. These are historical events and possible model pretraining exposure is unknown. Source review confirms an announcement, not that management's expectations were later realized.

On the `bf024bf` repository tree, case-insensitive fixed-string `rg` searched the repository excluding `fresh_event_blind`, this new directory, SVG/HTML and lockfiles. The following counts are number of matching files for exact company names and for an event-specific phrase. This is a limited text search, not proof of universal novelty; spelling variants, omitted file types and unsearched external datasets can hide overlaps.

| ID | Issuer | Company-name hits | Event-phrase hits | Source quality |
|---|---|---:|---:|---|
| F01 | Kyndryl | 1 | 0 | Issuer press release, date and launch confirmed |
| F02 | Instacart | 0 | 0 | Issuer press release, date and partnership confirmed |
| F03 | Viasat | 0 | 0 | Issuer press release, date and announced deployment confirmed |
| F04 | Xometry | 0 | 0 | Issuer-hosted NSF press release, date and partnership confirmed |
| F05 | Hexcel | 0 | 0 | Issuer press release, date and groundbreaking confirmed |
| F06 | Teradyne | 2 | 0 | Issuer press release, date and partnership confirmed |
| F07 | Alarm.com | 5 | 0 | Issuer press release, date and partnership confirmed |
| F08 | Fiverr | 0 | 0 | Issuer press release, date and product launch confirmed |
| F09 | John Deere | 0 | 0 | Issuer site appeared in search with dated announcement, but direct page access returned one empty line; independent full-page source verification remains incomplete |
| F10 | IDEXX | 10 | 0 | Issuer press release, date and product announcement confirmed |
| F11 | Agenus | 0 | 0 | Company press release in SEC exhibit, date and collaboration confirmed |
| F12 | CarGurus | 1 | 0 | Issuer press release, date and partnership confirmed |

Event phrase search strings, in row order: `Aviation Industry Cloud Solution`; `Dierbergs Markets`; `Viasat Amara`; `Thomasnet`; `Hexcel Applications Center`; `Teradyne Robotics and Analog Devices`; `Alarm.com Partners with Everon`; `Fiverr Go`; `enhanced digital self-repair tool`; `IDEXX Cancer Dx`; `Zydus Lifesciences`; `NASCAR Canada Series`. Matching company names in prior files include historical financial inputs: they are not evidence the same event was used, but four F06/F07/F10/F12 companies and F01 have appeared in repository material. If a benchmark requires 12 previously unseen companies, this candidate set does not meet that requirement. Two announcements are from 2026; a one-year outcome horizon after each extends beyond December 2026.
