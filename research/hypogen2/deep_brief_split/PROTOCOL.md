# Does splitting volume, price and cost, and allowing labelled estimates, improve the long brief?

Written 2026-12-22 before any event was chosen; frozen with events and code hashes before the first collection.

## Question

A review of the project said two instructions account for most of the quality of a multi-scenario brief: split the event into volume, price and cost before writing hypotheses, and allow estimates where nothing is disclosed, if they are labelled and carry a sensitivity. That came from repeated work on the same five questions, so it may only fit those. This run tests it on new events.

## Arms

| Arm | Instructions of `/events/deep` |
|---|---|
| **old** | `PROMPT` on `main` at `d2afe09` (`old_prompt.txt`, 851 characters) |
| **new** | The rewritten `PROMPT` on this branch (828 characters): the two ideas added, repeated rules cut |

Everything else is the same: schema, evidence, model, and the product's own `generate`. The model call is answered by a Claude agent. Neither instruction limits length.

- Evidence: one collection per event with the product's three rounds, used by both arms. Domains: `sec.gov`, three newswires and the issuer's own.
- One brief per arm and event, no redraws. Aliases: generator `sonnet`; judges, auditors and verifier `opus`.

## Events

Twelve company announcements dated 2026-12-08 to 2026-12-22, one per industry slot, that plausibly affect volume, price or cost. No issuer used in an earlier test here. First qualifying announcement found in each slot. Chosen by agents that do not see the instructions.

Doubts noted by the choosing agents, kept as they are: the Essity (H09) headline comes from a trade site, not the issuer; Karman (H12) is a syndicated copy of its Business Wire release; the LibertyStream (H02) page is its counterparty's; Diana Shipping (H05) is one vessel and Medtronic (H03) a minority investment, so both effects may be small.

## Outcomes, fixed in advance

1. **Preference (primary).** Each event judged twice with the order reversed; a preference needs both orders to agree. Question: which brief would better help a professional investor understand how the event reaches the income statement, judge its size, and decide what to check. Unsupported detail counts against a brief, length alone does not count for it.
2. **Errors.** Two auditors list errors in each brief against its evidence: contradictions, wrong arithmetic, undisclosed content stated as fact, estimates without a basis or an assumption. A third agent checks every listed error without seeing the arm, and marks it `material` (a conclusion or the size of an effect would change), `minor` or `rejected`.
3. **Counts**: length, estimates, calculations, figures the product's own check leaves open.

## Decision rule

**Replace the old instructions** if new is preferred in at least three more events than the reverse and has no more material errors in total than old. Otherwise keep the old ones. The exact two-sided sign test is reported beside the count.

## Known weaknesses

- Twelve events, one brief each. A lead of three can be chance.
- The label 【推估】 appears only in the new arm, so judges can tell that the two briefs follow different instructions, though not which is new.
- Generator, judges and auditors are from one model family. They measure usefulness and consistency with the evidence, not whether the scenarios come true.
- New briefs carry more estimates, so they offer more to get wrong. That is part of what is tested; this is why the rule counts material errors.
- Claude agents stand in for Codex.

## Size

About 65 agent calls: 2 to choose events, 12 collections, 24 briefs, 8 for judging, 18 for errors.
