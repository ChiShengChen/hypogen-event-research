# A0–A3 evaluation harness and sealed cohort

> **Status (2026-12-08):** the harness, the derived arms (S1, S2), synthesis (S3), the N+ control and the number audit are implemented with 40 offline tests. dev72 tuning results are below. The holdout ran on 2026-12-08 and 2026-12-11; its results are in [HOLDOUT-RESULTS.md](HOLDOUT-RESULTS.md). Production stays at #61.
>
> dev72 in brief:
> - **A0–A3** lose to N on all seven backbones.
> - **Selection and repair:** complete-card selection (S1) and format repair (S2) barely move the score.
> - **Synthesis instruction:** a call over the shortlist (S3) beats N, with a mean of 0.60.
> - **Matched control:** a native call with the same instruction (Nx) beats S3, with a mean of 0.38 for S3. The gain came from the instruction, not from Hypogen's shortlist.
> - **Number audit:** A1x and Nx both put almost no unsupported numbers on their cards (0.02 and 0.06 per card, against 0.39 for N). The shortlist shows no faithfulness gain (p = 0.15). Design: [PROTOCOL](PROTOCOL.md) · arms: [IMPLEMENTATION](IMPLEMENTATION.md).
> - **Holdout:** preregistered in [HOLDOUT.md](HOLDOUT.md) before the cohort was drawn. The primary comparison is Nx vs N; A1x vs Nx is secondary. Budget US$200.
> - **Holdout result (2026-12-11):** Nx beats N under both judge settings, which confirms the primary endpoint. A1x scores below Nx, so the shortlist costs. See [HOLDOUT-RESULTS.md](HOLDOUT-RESULTS.md).

## Design choices fixed before the cohort

| Choice | Value | Why |
|---|---|---|
| Sample | 12 development + 48 holdout 8-K events, one per issuer | PROTOCOL steps 1–2 |
| Allocation | every event on all seven backbones | 48 pairs per backbone, so each backbone can be tested on its own |
| Backbones | GPT: Astra, Terra, Luna, Sol (Codex CLI); Claude: Opus 5.5, Sonnet 5.5, Haiku 5.5 (Claude Code CLI) | the Claude family checks whether results hold beyond one model family |
| Judges | `gpt-5.6-sol` (as #72) and a Claude judge | each family's cards are also scored by the other family's judge (`--judge cross`) |
| Tuning set | `dev72`: #72's 24 archived events, checked against #72's sealed hash | already used by #72–74, so tuning on them spends no fresh data |
| Window | 8-Ks filed 2026-10-01 to 2026-12-04 (EDGAR `master.idx`, 2026 Q4) | likely after the backbones' training data; outcomes are not scored |
| Exclusions | every CIK in any committed file or archive, plus every prior cohort's exclusion lists (CIKs and names) | issuer-level split; covers all 24 #72–74 events |
| Excerpt | #72's rule: first 8-K item in a mapped group with ≥620 characters, cut at 2,100 | A0 sees the same input type as #72 |
| Group caps | development 3, holdout 12 per disclosure group | #72's groups, scaled from its cap of 6 per 24 |
| Non-operating screen | names matching securitisation or fund patterns are skipped | added to #72's rule before sealing |

Filings are visited in salted SHA-256 order (`econgen-2026q4`). Each accepted issuer fills the development set first, then the holdout, subject to the group caps. `cohort/cohort-log.csv` records the outcome for every filing examined. `cohort/seal.json` stores the hashes of the event files, the log, the exclusion list and the code, plus the index hash and the declared User-Agent. `verify` refuses changed files, overlapping issuers or wrong sizes. Every run checks it.

SEC rejects automated requests that do not declare a contact email. The builder reads the User-Agent from `--user-agent` or `SEC_USER_AGENT`, and records it in the seal.

## Run

| Step | What happens |
|---|---|
| `generate` | Per event × backbone: A0–A3 through `EconomicScenarioCodex`, the unchanged #61 `build_report` validation and shortlist, keeping the first `selected_id`. The native arm N uses #72's direct prompt and the same evidence. Up to 2 attempts, 360 s per call, medium reasoning/effort, offline, no tools. |
| `judge --judge sol\|opus\|sonnet\|haiku` | That judge scores the chosen comparisons (default all seven: A1–A3 vs A0, A0–A3 vs N). Each gets two fresh ballots with the positions reversed, using #72's judge prompt and card projection. |
| `report` | Win/tie/loss, paired score with issuer bootstrap CI, exact sign test, Holm within each family, cost, latency and candidate counts. |

The first `generate` call writes `orders.json`, a sealed random presentation order per comparison, and `run-seal.json`, which holds hashes of the harness, the arm prompts, the `research_app` files on the generation path, PROTOCOL.md and the cohort seal. Later calls refuse to continue if any of these change. A tuned pilot therefore starts a new `--out` folder.

Each model call is written once to `calls/<key>.json`, with its result, usage receipt and prompt hash, so an interrupted run resumes without repeating calls. A rate-limit, capacity, login or unsupported-model error stops dispatch and leaves the job unfinished, so a setup problem is never scored as an arm failing to deliver.

Claude calls run `claude -p` with no tools, no MCP servers, no settings, no saved session and no slash commands. Claude returns structured output through a validated tool call, which takes a turn by itself and may need another turn to fix a schema violation. Codex instead enforces the schema while decoding. Claude is therefore allowed 4 turns; with 1 turn, the Hypogen schema fails every time. Claude costs are the CLI's own `total_cost_usd`. Opus 5.5 needs Claude Code 2.1.280 or newer. `--max-calls` caps the new calls in one invocation. Failures are logged in `ledger.jsonl`.

### Scoring rules (as #72)

- Two ballots per pair. The same arm winning both counts as a win; an explicit tie or a disagreement counts as a tie.
- If only one arm delivers a card, that arm wins operationally and no ballots are sent. If neither delivers, it is a tie. Results using valid pairs only are reported separately.
- An arm whose job has not finished leaves the pair **pending**, not a loss.
- Holm families:
  - **primary**: A1 vs A0
  - **parity**: A1 vs N
  - **secondary**: A2, A3 vs A0
  - **versus_native**: A0, A2, A3 vs N

  Each is adjusted across the four backbones.
- Costs use #72's standard-API rate table and are not subscription billing. Judge tokens are reported without a price.
- Candidate counts are recorded before and after #61 validation (generated, kept, shortlisted and excluded), to separate generation from filtering.

## Commands

From the repository root, using the `requirements.txt` environment and a configured Codex CLI:

```bash
SEC_USER_AGENT="Name contact@example.com" python -m research.economic_eval_cohort build
python -m research.economic_eval_cohort verify

python -m research.economic_eval generate --study dev72 --dry-run        # jobs, ballots, #72-based cost estimate
python -m research.economic_eval generate --study dev72 --max-calls 300
python -m research.economic_eval judge --study dev72 --judge sol --comparisons A0vN,A1vN
python -m research.economic_eval report --study dev72 --judge cross      # output/economic-generation-eval/dev72/report/
python -m pytest -q tests/test_economic_eval.py tests/test_economic_generation.py
```

`--events`, `--backbones` and `--arms` restrict a run for smoke tests without changing the seal.

## Derived arms on dev72: selection and format repair

The sealed dev72 run left every Hypogen arm behind N on all seven backbones under both judges. Most first-choice cards came from `hypotheses`, the field that never fills financial_effect, baseline or public_check. Fully filled `stance_cases` or `business_linkages` candidates sat in the same validated shortlist in 454 of 603 pools. A1–A3 work through stance cases, so their changes rarely reached the judged card. A further 66 jobs were rejected by #61 validation, 41 of them only for formatting.

`research/economic_eval_derived.py` tests two product changes on the recorded outputs. It makes no generation calls, so N keeps equal compute and evidence. The rules below were fixed before any derived ballot was cast:

| Arm | Base | S1: complete card first | S2: format repair |
|---|---|---|---|
| A0s, A1s | A0, A1 | yes | no |
| A0sr, A1sr | A0, A1 | yes | yes |

- **S1** keeps the first candidate, in the shortlist's own order, whose seven judged fields are all non-empty. If none is, it falls back to the #61 first selection. Nothing is scored or rewritten.
- **S2** applies two fixes before the unchanged `build_report`:
  - It copies the research target and horizon into each hypothesis.
  - It drops assessment entries that cite invisible or repeated evidence.

  Content omissions are not repaired, such as a missing bull or bear hypothesis or identical mechanisms. The first recorded attempt that passes is kept, as a product with the repair built in would keep it. On every delivered attempt that needs no repair, the replay must reproduce the recorded shortlist exactly, or the run stops.
- **Ballots and order:** each arm meets the recorded N card under #72's judge prompt with two order-swapped ballots, in the base comparison's sealed order. A ballot whose prompt is byte-identical to one already recorded reuses that ballot at no cost, and its receipt names the source. This covers the same cards, order and judge.
- **Seal and output:** `derived-seal.json` holds the source run-seal hash and the code hashes. Every run re-checks the source dev72 seal against the current code. The output goes to `output/economic-generation-eval/dev72-derived/`.

dev72 is the tuning set. A rule that wins here is a candidate for the fresh holdout, not a result.

### Result (2026-12-08)

Neither change brings Hypogen close to parity. The score is the mean paired score against N across the seven backbones, where 0.5 is parity:

| Arm | `sol` judge | Cross-family judge | Source arm (`sol` / cross) |
|---|---:|---:|---:|
| A0s | 0.173 | 0.155 | 0.179 / 0.158 |
| A1s | 0.185 | 0.189 | 0.199 / 0.171 |
| A0sr | 0.199 | 0.185 | 0.179 / 0.158 |
| A1sr | 0.217 | 0.229 | 0.199 / 0.171 |

The best single cell is Luna A1sr under the Opus judge, at 0.396.

- **S1 changes the card but not the outcome.** Complete cards still lose, so the missing fields were not the bottleneck.
- **S2 helps only where many cards were rejected.** Its gain comes from delivered cards replacing automatic losses, mainly on Haiku and Luna.
- **N won 238 ballots against complete A1s cards.** By keyword:

  | Reason given | Share of ballots |
  |---|---:|
  | Separating rival explanations | 86% |
  | Whether the check could change the operating judgement | 72% |
  | Cash flow or scale | 60% |

  A typical complete Hypogen card asks a narrow, near-definitional question. An example is whether a note was reissued below par. The native card asks the most material question and names the rival explanation its check would rule out. An example is new funding need versus refinancing.

The bottleneck is what the top card argues, not which field it came from or whether it was delivered.

The run used 734 new ballots and reused 1,219:

| Judge | New ballots | Cost (US$) |
|---|---:|---:|
| `sol` | 488 | about 14, at #72's rate |
| Opus | 246 | 11.51 |

## S3 on dev72: one synthesis call over the shortlist

`research/economic_eval_synthesis.py` adds one call per event to the A1sr pipeline, on the same backbone and at the same effort. The arm is called A1x.

- **Inputs:** the call receives N's inputs plus every validated A1sr candidate and the report's open gaps.
- **Task:** it writes one card in N's fields and lists the candidate ids it builds on in `basis_ids`. The instruction asks for four things:
  - the question most likely to change the view of operations or cash flow;
  - the transmission path and its scale, with any estimate marked as such;
  - the main rival explanation and the public check that separates them;
  - a prediction and an invalidation that cannot both hold.

  Only facts from the candidates and the evidence may be used.
- **Checks and fallback:** an empty mechanism or a basis id outside the shortlist fails the attempt. After two failed attempts, the A1sr card is kept.
- **Seal and output:** `synthesis-seal.json` holds the derived seal hash, the prompt hash and the code hashes. The output goes to `output/economic-generation-eval/dev72-synthesis/`.

Two departures from the A0–A3 design must accompany any result:

- **Unequal compute:** A1x makes one call more than N.
- **Overlap with the judge:** its instruction covers the judge's criteria (materiality, rival explanation, discriminating check), although the judge prompt is unchanged.

A holdout test therefore needs a native control that gets the same instruction without candidates. It tells whether the shortlist adds anything beyond the instruction.

### Result (2026-12-08)

A1x is the first arm to reach or pass parity on most backbones. The score is the paired score against N; the A1sr column repeats the base arm's score for comparison:

| Backbone | `sol` judge | Cross-family judge | A1sr (`sol` / cross) |
|---|---:|---:|---:|
| Astra | 0.583 | 0.500 (Opus) | 0.250 / 0.188 |
| Terra | 0.292 | 0.413 (Opus) | 0.021 / 0.042 |
| Luna | 0.708 | 0.717 (Opus) | 0.292 / 0.396 |
| Sol | 0.438 | 0.435 (Opus) | 0.250 / 0.271 |
| Opus | **0.854** | — | 0.271 |
| Sonnet | **0.812** | — | 0.146 |
| Haiku | 0.500 | — | 0.292 |
| Mean | 0.598 | 0.605 | 0.217 / 0.229 |

- **Significant wins:** Opus and Sonnet survive Holm across the seven backbones, at 0.0015 and 0.016. Their cards are scored by the GPT judge, so this is not self-preference.
- **Terra still trails** under both judges.
- **Delivery:** synthesis delivered 160 of 161 eligible cards.

A1x cards are longer than N's on five backbones:

| Backbone | A1x median characters | N median characters |
|---|---:|---:|
| Opus | 1,644 | 1,082 |
| Haiku | 1,234 | 806 |

A1x wins 0.716 of the pairs where its card is longer and 0.398 where it is shorter. Length is therefore a live confound, alongside the extra call and the instruction overlap. The same-instruction native control addresses both. Until that control has run, this result shows only that the synthesis instruction helps on dev72. It does not show that Hypogen's shortlist adds anything.

Cost:

| Item | US$ |
|---|---:|
| Synthesis calls (165) | 8.48 |
| Opus ballots | 8.83 |
| `sol` ballots, at #72's rate | about 9 |

## N+ control on dev72: the same instruction without candidates

`research/economic_eval_control.py` adds arm Nx.

- **Inputs and instruction:** Nx receives N's inputs and the safety suffix that A1x receives. Its instruction is S3's instruction with every reference to candidates, gaps and `basis_ids` removed. Items 2–4 are word for word the same, and a test checks this.
- **Comparison:** A1x is judged against Nx with #72's prompt and two order-swapped ballots, in a newly sealed random order. The same judge pairing is used: `sol` for all backbones and Opus for the GPT backbones.
- **What this tests:** whether the validated shortlist adds anything once the instruction and the card length are matched.
- **What it does not test:** A1x still makes one more call than Nx.
- **Seal and output:** `control-seal.json` holds the synthesis seal hash, the prompt hash and the code hashes. The output goes to `output/economic-generation-eval/dev72-control/`.

### Result (2026-12-08)

With the instruction and card length matched, the shortlist does not help. Nx, a single call, does as well as A1x or better on most backbones. The score is A1x's paired score against Nx, where 0.5 is parity:

| Backbone | `sol` judge | Cross-family judge | Median characters (A1x / Nx) |
|---|---:|---:|---:|
| Astra | 0.500 | 0.595 (Opus) | 700 / 715 |
| Terra | **0.229** | 0.250 (Opus) | 586 / 591 |
| Luna | 0.521 | 0.762 (Opus) | 683 / 637 |
| Sol | 0.292 | 0.225 (Opus) | 771 / 808 |
| Opus | 0.521 | — | 1,644 / 1,302 |
| Sonnet | 0.333 | — | 1,136 / 1,158 |
| Haiku | 0.292 | — | 1,234 / 1,254 |
| Mean | 0.384 | 0.425 | |

- **Terra:** Nx's win survives Holm under the `sol` judge (0.031).
- **Other backbones:** no other comparison survives Holm. Luna leans towards A1x only under the Opus judge (0.762, Holm 0.089), and sits at parity under `sol`.
- **Length:** card lengths are now matched except on Opus.
- **Pending:** 12 Opus ballots are still pending after safeguard refusals.

S3's gain over N therefore came from the instruction, not from Hypogen's candidates. On dev72, a single call with that instruction is the stronger and cheaper top card.

Cost:

| Item | US$ |
|---|---:|
| Nx generation | 6.45 |
| Opus ballots | 8.55 |
| `sol` ballots, at #72's rate | about 9.3 |

## Number audit on dev72: are the cards' numbers in the evidence?

`research/economic_eval_audit.py` checks every number in the recorded cards against the data the model could see. It makes no model calls. This design was written before any audit result was computed.

- **Why:** the judge asks which card is more worth an hour of research. It does not check whether a card's numbers are in the filing. Hypogen is built for traceable claims, so if its shortlist adds anything once the instruction is matched, it should show here rather than in judge preference.
- **Arms:** A1x and Nx, which share the instruction "推算要標明，不得新增數字或事件". N and A1sr are reference arms. N's instruction does not ask for derived numbers to be labelled, so its counts of unlabelled derivations are not comparable.
- **Visible data:** the event text, cutoff, target, horizon, the 8-K excerpt and its URL, which is the native data N and Nx received. A1x also saw Hypogen candidates. Those are not ground truth: a number found only in the candidates is recorded as inherited, not grounded.
- **Extraction:** amounts, percentages and counts.
  - Excluded: URLs, accession and registration numbers, CIKs, form and item names (8-K, Item 2.03, Exhibit 99.1), evidence ids, fiscal-period labels (FY2025, Q3, 第三季), list markers, durations (180 天, 3 個月), and bare integers below 100 with no currency, scale, percent or count unit.
  - Dates are audited separately.
- **Matching:** a card number is grounded when it equals an evidence number of the same kind, percent with percent and amount with amount.
  - Tolerance: the rounding implied by the card's stated digits, at least 0.5% and at most 5% of the value.
  - Scales are normalised: 萬, 億, million, M and so on. Evidence that says "in thousands" or "in millions" also contributes the scaled values.
- **Classes**, each distinct value counted once per card in its best class:
  1. **grounded**;
  2. **labelled derivation, reproducible**: the sentence carries a derivation marker (推算, 估算, 換算, ×, ÷, = and similar), and the value is one operation on grounded or already reproduced numbers in the same sentence. Allowed operations are + − × ÷, percent of, and ratio as percent; 2, 4 and 12 may serve as the second operand. Tolerance is the value's own or 1%, whichever is wider;
  3. **unlabelled, reproducible**: as 2, without a marker;
  4. **labelled derivation, not reproducible**, for example when the inputs sit in another sentence;
  5. **no source**: none of the above.
- **Primary measure:** class 5 numbers per card, A1x against Nx, paired by event and backbone. Tested with a sign test, pooled and per backbone (Holm).
- **Secondary measures:**
  - classes 4 and 5 per card;
  - the share of cards with any class 5 number;
  - class 5 per 1,000 characters, because Opus's A1x cards run longer.
- **Dates:**
  - **grounded**: the evidence states the date, or it is the cutoff or the horizon;
  - **planning**: it falls inside the research window;
  - **background**: it falls before the cutoff and is not in the evidence;
  - **out of window**: it falls after the horizon in the prediction or invalidation field. Instruction item 4 asks for both fields to be checkable within the research period.
- **Rule check:** a blinded sheet of up to 60 numbers: 20 class 5 numbers from each of A1x and Nx, and 10 grounded numbers from each.
  - The arm and the rule's class are hidden, and the key is kept in a separate file.
  - A person marks each number as in evidence, valid derivation, outside knowledge, fabricated or extraction error.
  - Until the sheet is filled in, the rule's error rate is unknown.
- **Decision, fixed before results:**
  - **Faithfulness gain:** A1x has fewer class 5 numbers than Nx in the pooled sign test (p < 0.05), in the same direction on at least five of seven backbones. The shortlist's value is then faithfulness, and the product should keep it as the writer's input or as a checker.
  - **No gain:** otherwise, the shortlist adds neither judge preference nor faithfulness on dev72.
- **Output:** `output/economic-generation-eval/dev72-audit/`. The summary records the hashes of the audit code and of each source seal.

### Result (2026-12-08)

The shortlist does not make A1x measurably more faithful than Nx: neither arm puts unsupported numbers on its cards. The instruction is what cuts unsupported numbers.

**Rule changes after the first run.** A random sample of 40 class 5 numbers, drawn from all arms, showed extraction errors, so rule 2 changes the extraction. Both runs are kept: rule 1 in `dev72-audit-rule1/`, rule 2 in `dev72-audit/`.

- **Ids and file names:** candidate ids such as `hypothesis-d7668d…`, hex id prefixes, file names such as `pct-20240911.htm`, compact dates, `424B` without a digit, and item lists joined by 或 are now excluded. Candidate ids appear only on A1x, so this fix moved the result towards A1x.
- **Bare numbers:** a bare number is now kept only if it has a thousands separator, which drops references such as 302/906 and 4.02. Zero values are no longer counted.
- **Recognition:** a lowercase `k` is now read as thousands, and spelled-out English numbers in the evidence, such as "eleven", now count as evidence numbers.
- **Sheet:** a short class 5 sample is filled up with class 4 numbers.

| Arm | Cards | Numbers per card | Grounded | Class 5 per card | Classes 4+5 per card | Cards with class 5 | Background dates per card |
|---|---:|---:|---:|---:|---:|---:|---:|
| A1x | 161 | 2.51 | 65% | 0.019 | 0.53 | 1.9% | 0.93 |
| Nx | 163 | 2.98 | 63% | 0.061 | 0.61 | 5.5% | 0.17 |
| N | 168 | 2.19 | 63% | 0.387 | 0.67 | 19.6% | 0.25 |
| A1sr | 161 | 0.75 | 90% | 0.050 | 0.06 | 3.1% | 0.41 |

Paired by event and backbone, comparing the first arm's class 5 count with the second's:

| Comparison | Fewer | Same | More | Sign test p |
|---|---:|---:|---:|---:|
| A1x vs Nx (primary, rule 2) | 9 | 147 | 3 | 0.15 |
| A1x vs Nx (primary, rule 1) | 25 | 117 | 17 | 0.28 |
| A1x vs Nx, classes 4+5 | 29 | 112 | 18 | 0.14 |
| A1x vs N | 33 | 126 | 2 | < 0.001 |
| Nx vs N | 27 | 133 | 3 | < 0.001 |
| A1sr vs N | 32 | 127 | 2 | < 0.001 |

**Primary measure:** six of seven backbones lean towards A1x, but the pooled p is 0.15, so the decision rule is not met under either rule version. On dev72 the shortlist shows no faithfulness gain.

**What class 5 holds in A1x and Nx.** All 13 numbers were read by hand, and none looks fabricated:
- 5 of Nx's 10 are "11 FHLBanks" on one event. That is true, but it is not in the 2,100-character excerpt.
- 4 are correct commission arithmetic split across sentences, for example 5,000 萬 × 3% = 150 萬.
- 1 is a rating-agency criterion to check, not a claim.
- A1x's 3 are correct derivations of more than one step, for example 18,627 / 98,627 ≈ 18.9%.

**Instruction effect.** "推算要標明，不得新增數字" cuts class 5 by 84–95% against N, with or without the shortlist. This is exploratory: N was not asked to label derivations.

**A1sr.** Hypogen's own selected card has few unsupported numbers because it has few numbers at all. That thinness matches why it loses to N on cash and scale.

**Dates.** A1x cards carry 0.93 background dates per card, against Nx's 0.17. Of A1x's 150 background dates, 136 appear verbatim in its candidates, so Hypogen's shortlist introduced them. Most are the last reported quarter-end used as a baseline, such as 截至 2024-06-30. This is outside the evidence but checkable, and it does not read as fabrication. Out-of-window check dates are near zero in every arm.

**Rule check.** `dev72-audit/sheet.csv` holds 60 blinded numbers:
- A1x: 3 class 5, 17 class 4 and 10 grounded.
- Nx: 10 class 5, 10 class 4 and 10 grounded.

The key is in `sheet-key.csv`. The sheet is not yet filled in, so the rule's error rate is still unknown. Class 4 samples read so far are correct multi-step derivations.

**Limits.**
- Derivation checks stop at one operation within one sentence, and ≈ is not a marker. Multi-step derivations therefore land in class 4, or in class 5 when unlabelled.
- Illustrative numbers and forecast thresholds count as class 5. This affects N, but none of A1x's or Nx's class 5 numbers is one.

## Not yet implemented

- The blinded human spot-check sheet (PROTOCOL step 5). The cross-family judge is in place.
- Per-criterion secondary scoring (PROTOCOL step 7).
- Source-repair sensitivity, and packaging of `audit.zip` and the paper tables.

These are needed before any holdout claim. They do not block the development pilot.
