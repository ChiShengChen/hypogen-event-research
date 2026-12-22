# Gap-search test: results

Run on 2026-12-22. Protocol in `PROTOCOL.md`, frozen and pushed at `74a1828` before the first call. All briefs were committed before judging (`9c91874`). Decoded votes and errors are in `summary.json`.

## Outcome

**By the rule fixed in advance, `refine` passes and is turned on when a caller names public domains.**

| Twelve events | refine | Other arm | Undecided | Exact sign test |
|---|---|---|---|---|
| refine vs draft | 12 | 0 | 0 | p = 0.0005 |
| refine vs reread (rewritten without new material) | 11 | 0 | 1 | p = 0.001 |

| | draft | reread | refine |
|---|---|---|---|
| Distinct confirmed errors: material | 1 | 0 | 1 |
| Distinct confirmed errors: minor | 3 | 4 | 5 |
| Characters per brief (min / mean / max) | 5,544 / 6,621 / 8,547 | 6,895 / 7,823 / 9,638 | 7,067 / 8,060 / 9,575 |
| Figures the product's own check leaves open | 66 | 85 | 116 |
| Model calls per brief, beyond the draft | 0 | 1 | 5 |

The auditors listed 20 errors; the verifier rejected one, and five repeat the other auditor's finding, which leaves 14. I recomputed both material ones and agree with them.

The 12 plans asked 36 questions. 32 were answered with 60 new documents, 22 of them another passage of a filing already cited.

## Reading it

- **The gain comes from the material, not from the second pass.** Against a rewrite of about the same length without new material, refine still wins 11 to 0. Reread vs draft was not judged, because the protocol asked for it only if refine failed.
- **What the search brought back** was mostly the part of a filing that the first collection had skipped: remaining performance obligations by year, take-or-pay terms, revenue by channel or region, price against volume. Judges name these in nearly every reason.
- **Both material errors are in estimates that rest on an assumption**, one per arm. In H10 (Saint-Gobain, draft) the brief sets a lease multiple of 3 to 5 but computes only 4; at 5 the margin gain it calls certain disappears. In H06 (Eaton, refine) it rounds a build period of 1.0 to 1.3 years up to two "so as not to understate" the yearly amount, which does understate it: 17% of capital spending instead of about 23%.
- **More figures stand without a stated origin**: 116 against 66. The brief became more useful and harder to check at the same time.

## What this cannot say

- Twelve events, one brief per arm. The events had been used in `../deep_brief_split`.
- Generator, judges, auditors and verifier are Claude models; Claude agents stand in for Codex. No scenario is scored against what happened later.
- Refine had more evidence, and the judges saw that. That is what the option does, so it is not a flaw in the comparison, but the result says nothing about better reasoning on the same evidence.
- Production also has the SEC revenue table, which was absent here.

To rerun, check out `9c91874`: `run.py` refuses to run once the product files it was frozen with have changed.
