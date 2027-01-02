# Source and overlap audit

All 12 sources are primary issuer investor announcements. AGCO and Shutterstock sources are issuer-hosted PDF announcements. All 12 pages were opened; publication dates, title fragments and quote fragments were checked against the issuer text. `source_quote` is an exact fragment after whitespace normalization (the AGCO PDF inserts a line break). `source_title` is also a verbatim title fragment. `event_text` is a factual paraphrase that may contain details not present in the shorter quote, and must not be mislabeled as a quotation or leaked to only one arm.

Dates and content are drawn only from the selected announcement, not later disclosures. The title and quote describe the issuer’s contemporaneous assertion; they do not establish that later promised results occurred. The selected events are public historical announcements, so prior model training contamination cannot be ruled out.

Target company names were compared case-insensitively with the complete target lists in the immediately preceding four rounds: 8 + 12 + 12 + 12 events. There were no exact target-name matches. Exact issuer name and event-specific phrase were also searched with case-insensitive fixed-string `rg` in `/tmp/hypogen-goal-235`, excluding the three earlier experiment folders, SVG, HTML, lockfiles and this external dataset. The number of matching files is shown; WM is only two characters and may match many unrelated substrings. These limited checks cannot establish universal novelty, match all aliases, or prove absence from model training. Matching an issuer name in another repository file does not prove its selected event was previously tested.

| ID | Target | Announcement date | Issuer name file hits | Event phrase file hits |
|---|---|---|---:|---:|
| Q01 | GXO Logistics | 2025-05-06 | 0 | 0 |
| Q02 | Alnylam Pharmaceuticals | 2025-03-20 | 1 | 0 |
| Q03 | Crocs | 2025-11-17 | 1 | 0 |
| Q04 | Datadog | 2025-04-23 | 7 | 0 |
| Q05 | Kimberly-Clark | 2025-05-01 | 9 | 0 |
| Q06 | WM | 2025-04-02 | 205 | 0 |
| Q07 | AGCO | 2025-04-28 | 93 | 0 |
| Q08 | Duolingo | 2025-04-30 | 44 | 0 |
| Q09 | Hims & Hers | 2025-11-13 | 2 | 0 |
| Q10 | Johnson & Johnson | 2025-01-13 | 10 | 0 |
| Q11 | Shutterstock | 2025-01-07 | 2 | 0 |
| Q12 | Lowe's | 2025-08-20 | 11 | 0 |

For exact event phrases, file paths and sources see `dedup.json` and `events.json`.

Q12 source quote was updated before generation to the original 2025-08-20 Lowe’s announcement footnote: “Pro forma 2024 revenue of $6.5 billion and adjusted EBITDA of $635 million are unaudited”. The footnote refers to Foundation Building Materials, the acquisition target named in the title, and the pro forma and unaudited qualifiers must be preserved. No subsequent disclosure was used. Event-phrase and company checks remain valid. Final `events.json` SHA-256: `10b3da1f1956d884dbf58cebe88b2f35e78e15eb5bf775386d795fc9443e3e81`.

Q12 second excerpt E2: the same issuer original announcement states `FBM generated approximately $6.5 billion in revenue`; E1 remains the separate footnote specifying the pro forma amounts are unaudited. E2 makes the economic subject explicit. The two excerpts are separate; they are not represented as a contiguous quotation.
