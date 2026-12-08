# A0–A3 evaluation harness and sealed cohort

> **Status (2026-12-08):** the harness, the derived arms (S1, S2), synthesis (S3) and the N+ control are implemented with 33 offline tests. dev72 tuning results are below; the holdout has not been drawn. **No confirmatory results.** Production stays at #61.
>
> dev72 in brief:
> - **A0–A3** lose to N on all seven backbones.
> - **Selection and repair:** complete-card selection (S1) and format repair (S2) barely move the score.
> - **Synthesis instruction:** a call over the shortlist (S3) beats N, with a mean of 0.60.
> - **Matched control:** a native call with the same instruction (Nx) beats S3, with a mean of 0.38 for S3. The gain came from the instruction, not from Hypogen's shortlist. Design: [PROTOCOL](PROTOCOL.md) · arms: [IMPLEMENTATION](IMPLEMENTATION.md).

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

## Not yet implemented

- The blinded human spot-check sheet (PROTOCOL step 5). The cross-family judge is in place.
- Per-criterion secondary scoring (PROTOCOL step 7).
- Source-repair sensitivity, and packaging of `audit.zip` and the paper tables.

These are needed before any holdout claim. They do not block the development pilot.
