# A0–A3 evaluation harness and sealed cohort

> **Status (2026-12-07):** cohort builder, generation, blind judging and report implemented with 19 offline tests. A live smoke test on one #72 event (Luna and Haiku, A0 and N, both judges) ran end to end. **No study results yet.** Production stays at #61. Design: [PROTOCOL](PROTOCOL.md) · arms: [IMPLEMENTATION](IMPLEMENTATION.md).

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

## Not yet implemented

- The blinded human spot-check sheet (PROTOCOL step 5). The cross-family judge is in place.
- Per-criterion secondary scoring (PROTOCOL step 7).
- Source-repair sensitivity, and packaging of `audit.zip` and the paper tables.

These are needed before any holdout claim. They do not block the development pilot.
