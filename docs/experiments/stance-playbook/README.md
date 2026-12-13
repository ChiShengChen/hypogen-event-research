# Stance playbooks: hypothesis cards settled by SEC XBRL

Status: **the resolver is built, and a pipeline test ran on dev72 (2026-12-09).** The test cards come from 2024 events, which are inside the backbones' training data, and they were translated by hand. Nothing here says whether one generator is better than another.

## Why

Judge preference has no ground truth, and the research-lead instruction was written against the judge's rubric. Twenty-day returns are dominated by noise that has nothing to do with operating hypotheses. What a hypothesis card actually claims is operational: the next 10-Q will show X. That claim can be settled automatically from the issuer's XBRL facts.

A stance playbook is the layer between a hypothesis and that check. It turns the card into signposts. For each signpost it records:

- which reported number would move, for which period, and against which baseline;
- how likely each outcome is;
- which stance (bull, base or bear) each outcome supports.

The same structure is the product's valuation research script, and it is the benchmark's primary outcome.

The app already has pieces of this: `stance_cases`, `HypothesisDriverLink`, `PEValuation` and `ForecastRegistration` / `resolve_forecast` in `research_app/`. They are not connected to the generated cards. Resolution needs a human to paste a disclosure paragraph, and the metric is free text. This module adds the missing part: a structured signpost, and automatic point-in-time resolution against XBRL.

## Signpost

`research/stance_playbook.py`, `Signpost`:

| field | meaning |
|---|---|
| `metric` | One of 25 mapped metrics, or a sum or difference of them, such as `revenue - interest_expense` or `operating_lease_current + operating_lease_noncurrent`. |
| `period_end`, `duration` | `quarter`, `half`, `nine_months`, `year` or `instant`. |
| `baseline` | `prior_period` or `year_ago` use the comparison period as reported by the filing that settles the signpost. `latest_known` uses the latest value public at the cutoff. |
| `band`, `lower`, `upper` | `relative` measures the deviation from the baseline as a fraction, `change` measures it in units, and `level` compares the value itself with the bounds. Below `lower` is the zone `below`, above `upper` is `above`, and anything in between is `within`. |
| `p_below`, `p_within`, `p_above` | Probabilities, summing to 1. |
| `stance_below`, `stance_within`, `stance_above` | The stance each zone supports. |
| `deadline` | The latest filing date that counts. The default is the period end plus 100 days. |
| `source_text` | The card sentence this signpost translates. |

A `Playbook` holds up to three signposts or an `abstain_reason`, never both.

## Resolution rules

- **Concepts.** Each metric lists its us-gaap concepts in priority order. A filing that reports several of them counts once, under the first. This way, an issuer that switched from `Revenues` to `RevenueFromContractWithCustomer…` keeps its original report.
- **Derived quarters.** If a filing reports a quarter only as a year-to-date total, the quarter is that total minus the shorter year-to-date total with the same start. Q4 and cash-flow quarters come out this way.
- **Which value counts.** The actual value is the first one reported after the cutoff.
- **Statuses.**
  - `already_public`: a value for the period was public at the cutoff.
  - `pending`: nothing has been reported yet, before the deadline.
  - `not_reported`: nothing was reported by the deadline.
  - `late`: the first report came after the deadline.
  - `no_baseline`: the baseline is missing, or is zero under a relative band.
- **True before the event.** A `level` band whose baseline already sits in the most likely zone is flagged `true_before_event`.
- **Segments.** companyfacts rows carry no dimensions, so segment-level facts cannot be resolved here. A signpost needing them would have to read the filing's own XBRL instance.

## Scoring

The ranked probability score (RPS) over the three ordered zones. Lower is better.

It is reported against two references:

- uniform probabilities;
- the issuer's own history, available when at least 4 past periods were public at the cutoff. The history reference is the frequency of each zone under the same baseline rule over up to 8 past periods, with add-one smoothing.

Skill is `1 − mean RPS / mean reference RPS`. The history reference asks whether the hypothesis tells us more than the issuer's usual quarter-to-quarter variation.

## Pilot: the 24 dev72 Opus A1x cards

**Rules.** I translated each card by hand: the metric, the period and the direction the card states.

- **Probabilities** follow a fixed rule from the stated direction, so the translator's own knowledge of 2024 outcomes cannot enter:

  | Stated direction | below / within / above |
  |---|---|
  | up | 0.2 / 0.3 / 0.5 |
  | down | 0.5 / 0.3 / 0.2 |
  | not down | 0.2 / 0.4 / 0.4 |
  | not up | 0.4 / 0.4 / 0.2 |

- **Bands** are ±5% for flows and ±2% for balances and share counts, unless the card gives a number.
- **Stance labels** follow the card's own bull and bear wording.

The playbooks are in `pilot-dev72-opus-a1x.json`.

| | |
|---|---:|
| cards translated / abstained | 14 / 10 |
| signposts, all resolved | 19 |
| landed in the card's favoured zone | 14 of 19 |
| flagged true before the event | 1 (N12: sponsor notes were already US$1.2M against a "more than US$250k" prediction) |
| mean RPS, card vs uniform | 0.161 vs 0.234 (skill +0.31) |
| skill vs the issuer's own history (16 signposts) | +0.19 |

Why the 10 cards abstained:

| Reason | Count | Events |
|---|---:|---|
| Governance, personnel or disclosure events | 6 | N10, N14, N16, N17, N18, N24 |
| A specific instrument no standard concept identifies | 2 | N09, N21 |
| A company-defined leasing metric | 1 | N15 |
| A direction that depends on what the 8-K never said | 1 | N07 |

These numbers test the pipeline. They are not evidence about the generator: the events are contaminated, there is one translator, the probabilities are mechanical and n = 19.

## What the pilot showed

1. **42% of cards from the strongest arm cannot be settled from the financial statements.**
   - Most of them came from 8-K items that the random cohort draws: director changes, officer appointments and similar.
   - A benchmark built on this layer needs either an event filter or a separate coverage outcome. Otherwise, generators that write numeric claims win by construction.
2. **Cards state directions, not magnitudes.** "Higher than Q2" becomes a coin toss between `within` and `above`, depending on the default band.
   - The decomposer has to take magnitudes from the card's `financial_effect`, where the card gives them.
   - Where the card gives none, the signpost should be scored on direction alone and labelled that way.
3. **Absolute thresholds can be true before the event.** N12 is the example. The decomposer rule should prefer `relative` or `change` bands, and the resolver flags `level` bands that were already true at the baseline.
4. **Concept choice changes meaning.**
   - Coca-Cola's "short-term borrowings and notes" resolved to `CommercialPaper`.
   - Each value records its concept, accession number and filing date, so a reviewer can spot-check any of them.

## Decomposer

`research/stance_decompose.py` translates cards into playbooks with one fixed model (Sonnet).

- **What it sees.** The card's seven fields, the event date, the issuer, and the issuer's last periodic reports public at the cutoff. It does not see the arm or the backbone.
- **No forecasting.** The model states the direction the card claims: up, down, not down, not up or flat. The code turns that into the fixed probabilities above; flat is 0.25 / 0.5 / 0.25. Bounds come from the card when it gives a number. Otherwise the default bands apply.
- **Checks in code.** Each signpost must quote the card verbatim, fit the resolver's schema and name a period after the cutoff. A card that fails gets one more attempt with the errors listed, then is recorded as `invalid`. A playbook with no signpost marked as carrying the core claim is recorded with `core_covered: false`.

### Agreement with the hand translation (2026-12-10)

Twenty dev72 cards cost US$0.49. Eight of them are Opus A1x cards from the pilot above.

| | |
|---|---:|
| same decision to translate or abstain | 7 of 8 |
| hand signposts recovered (metric, period and baseline) | 6 of 7 |
| extra signposts | 2 |
| stance labels differing in at least one zone | 3 of 6 matched signposts |

Stance labels are the unstable part. They do not enter the RPS, but the "supports" column should not be read as a result yet. One sentence can also become two signposts, so scores should be averaged within a card first.

### Holdout, all seven backbones (2026-12-10 and 2026-12-11)

1,344 cards, US$30.63 (US$0.023 per card). The events are from October 2026, so all 463 signposts are pending.

| | N | A1 | A1x | Nx |
|---|---:|---:|---:|---:|
| translated | 85 | 59 | 86 | 78 |
| abstained | 250 | 247 | 247 | 255 |
| no card from the generator | 0 | 30 | 3 | 3 |
| invalid | 1 | 0 | 0 | 0 |
| signposts | 143 | 79 | 127 | 114 |
| cards with a signpost on the core claim | 77 | 56 | 69 | 64 |
| signposts with a magnitude from the card | 25 | 4 | 13 | 27 |

Translated cards by backbone, out of 192 each:

| Astra | Terra | Luna | Sol | Opus | Sonnet | Haiku |
|---:|---:|---:|---:|---:|---:|---:|
| 13 | 27 | 41 | 13 | 85 | 74 | 55 |

Why 999 cards abstained:

| Reason | Count |
|---|---:|
| governance, personnel or disclosure event | 450 |
| no standard concept | 354 |
| direction not stated | 71 |
| segment only | 56 |
| other | 37 |
| company-defined metric | 31 |

- **Coverage is low and uneven.** 24% of delivered cards translate. The Claude backbones' cards translate far more often (29–44%) than the GPT backbones' (7–21%), whose cards are shorter and name fewer reported numbers.
- **Few matched cells.** Both cards of a pair translate in 51 cells for A1x vs Nx (22 events), 57 for Nx vs N (23 events) and 50 for A1x vs N (26 events). A paired comparison of settled scores will rest on about half the events, mostly on Claude backbones.
- **Events.** 41 of 48 events have at least one translated card.
- **Timing.** 283 signposts end on 2026-12-31 and 125 on 2027-03-31. Seventeen end on 2026-10-31 and settle first.
- **Missing issuers.** Two issuers have no companyfacts. Their signposts will end as `not_reported`.
- Coverage is an outcome of its own here. It says nothing yet about which arm predicts better.

## Not built yet
- **Valuation.**
  - Each stance needs a value range. Forward P/E fails for loss-making issuers, so cash runway, dilution and EV/sales are needed as well.
  - Each playbook also needs the stance implied by the current price.
  - A first step is in [`../stance-dossier/README.md`](../stance-dossier/README.md) (2026-12-13): what crossing each threshold is worth, by channel, with runway, dilution and EV/sales for loss-making issuers. It gives a sensitivity for each signpost, not a value range for each stance, and it does not say which stance the price implies.
- **Segment-level resolution** from the filing's own XBRL instance.

## Reproduce

The fetch step needs a contact address for SEC. The address is not stored anywhere in the repository.

```bash
SEC_USER_AGENT="Name contact@example.com" python -m research.stance_playbook fetch \
  --playbooks docs/experiments/stance-playbook/pilot-dev72-opus-a1x.json
python -m research.stance_playbook resolve \
  --playbooks docs/experiments/stance-playbook/pilot-dev72-opus-a1x.json \
  --now 2026-12-09 --out output/stance-playbook/pilot-dev72
```

The decomposer. `--root` is where the cards are and `--events-root` is where the study's events are sealed:

```bash
SEC_USER_AGENT="Name contact@example.com" python -m research.stance_decompose fetch --study holdout
python -m research.stance_decompose run --study holdout --max-calls 1500
python -m research.stance_decompose playbooks --study holdout --out output/stance-playbook/decompose/holdout/playbooks.json
```
