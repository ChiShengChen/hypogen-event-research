# Hypogen: economic mechanism generation — illustrated implementation

> **Status (2026-12-07):** implemented *isolated prompt-level research arms* and offline tests; **no live model runs, blind ballots, holdout outcomes or deployment claims**. The original production adapter and selection logic remain unchanged. Study protocol: [PROTOCOL](PROTOCOL.md).

## 1. Why this change

Prior [#72](../top-one-four-backbones/README.md) top-one evaluation found Hypogen lagging native responses on all four backbones. [#73](../frozen-top-one-reselection/README.md) found 48/96 frozen candidate pools with no observed winner. [#74](../terra-19-case-audit/findings.md) showed that simply restoring the public-check field did not overturn Terra's 19 all-loss pools. These are diagnostics from previous development cases, not evidence that the new arms work.

## 2. Economic mechanism and counterfactual

Define an event `E`, affected unit `u`, as-of cutoff `t`, horizon `T` and a *specific* no-event baseline `B`. The hypothesis should trace:

`event → identifiable unit → Δ relative to B → money channel → public observable → falsifier`.

```mermaid
flowchart TD
  E["Timestamped corporate event"] --> U["Identify economic unit / attribution"]
  U --> B{"Supported counterfactual baseline?"}
  B -->|Yes| D["Calculate / describe incremental channel"]
  B -->|No| G["Record unknown baseline, no invented delta"]
  D --> R["Revenue: price × realized volume × mix"]
  D --> C["Costs: variable / fixed / interest"]
  D --> S["Shares: dilution and per-share effect"]
  R --> V["Public discriminator vs rival explanation"]
  C --> V
  S --> V
  G --> V
  V --> F["Same-scope prediction and falsifier"]
  F --> H["Unchanged #61 validation and shortlist selection"]
```

### Accounting bridge (identity is not causal evidence)

For matched product/period units, incremental sales can be written as

\[
\Delta R = \sum_u(P_{u,1}Q_{u,1} - P_{u,0}Q_{u,0})
\]
\[
\Delta OP = \Delta R-\Delta VC-\Delta FC,\qquad
\Delta EPS = NI_1/S_1-NI_0/S_0.
\]

The counterfactual subscript 0 refers to what would occur *without* the focal event, not automatically the previous filing's reported value. If a denominator, source or suitable comparison is missing, mark the quantity **unknown**, rather than assigning a numerical effect.

## 3. Controlled experiment layout

```mermaid
flowchart LR
  I["Same event, point-in-time sources, backbone"] --> A0["A0: #61 unchanged"]
  I --> A1["A1: baseline + incremental bridge"]
  I --> A2["A2: A1 + competing mechanisms"]
  I --> A3["A3: A2 + accounting sanity constraints"]
  A0 --> V["Same schema / validator / shortlist"]
  A1 --> V
  A2 --> V
  A3 --> V
  V --> O["First selected hypothesis per arm"]
  O --> J["Blind swapped ballots vs A0 and native"]
  J --> P["Win / tie / loss, cost, latency, error audit"]
```

**Implemented interface:** `research/economic_generation.py`. Subclasses of `ScenarioCodex` and `ScenarioLive` extend the existing `hypothesis_extension`; A0 appends an empty suffix. The base `hypotheses` method is unchanged; generation uses the same schema and a single call. No runtime selector modifications; a structured native-response comparator, source manifest, sealed holdout and evaluation scripts are still required for an end-to-end benchmark.

### A0–A3 intervention matrix

| Arm | Added instructions | Must remain fixed |
|---|---|---|
| A0 | None | Exactly #61 generation prompt |
| A1 | Unit, baseline, signed incremental financial pathway, public discriminator | Same candidate caps and schema |
| A2 | A1 + alternative/displacement mechanism | Same scoring and selector |
| A3 | A2 + gross/net, debt-vs-profit, scope/period and dilution checks | No new post-hoc filtering |

## 4. Four grounded case templates

| Event | Tempting but unjustified leap | Comparison baseline / available discriminator |
|---|---|---|
| New debt | financing ⇒ operating growth | net debt after refinancing, incremental funded project vs already-approved plan, net interest expense |
| Equity/ATM | cash raised ⇒ profitable expansion | net proceeds vs same-period burn, runway and diluted per-share earnings |
| Capacity ramp | announced nameplate ⇒ new recognized sales | usable capacity and sell-through vs existing ramp and cannibalized volume |
| Price increase | list price ⇒ proportional profit increase | realized price by matched customer/cohort, volume response, variable costs and mix |

For management changes, an attributable decision must occur *after* appointment and be compared against prior planned actions. For property transactions, use same-asset NOI rather than gross rent alone. Do not retrofit any of the 19 historical diagnostic answers as a held-out success.

## 5. Research invocation

The module is opt-in; it is **not** selected by `configured_adapter()`.

```python
from research.economic_generation import EconomicScenarioCodex
adapter = EconomicScenarioCodex(arm="A1")  # requires configured Codex CLI
# Supply the same research context used for the A0 arm, then:
result = adapter.hypotheses(context)
```

For a compatible model API use `EconomicScenarioLive(arm="A1")`. The environment and inference paths follow `research_app.adapters`; the arm only changes generation instructions. Run local offline contract tests:

```bash
python -m unittest tests.test_economic_generation -v
```

**Tests check** A0 extension parity, A1–A3 prompt shape and one generation call, unchanged schema, invalid-arm rejection and Live interface. They mock `_generate` and therefore do **not** measure generation quality.

## 6. Next implementation gates

1. ~~Confirm offline tests~~ Done: the 4 arm tests pass with `requirements.txt` installed; the harness adds 13 offline tests, including fixture traces through `build_report` and candidate counts.
2. ~~Build a frozen evaluation harness~~ Done: [EVALUATION](EVALUATION.md). It records candidates before and after validation, plus failure reasons.
3. Construct and seal 12 development and 48 holdout events before looking at results. The builder and exclusions are done (all #72–74 issuers are excluded); the EDGAR download is pending a declared User-Agent.
4. Run all four backbones at the same invocation ceilings; log tokens, wall-clock, retries and missing outputs. The harness is ready; nothing has run.
5. Generate swapped blind ballots vs A0 and native, adjudicate conflicts and conduct human/alternative-judge sensitivity. The primary judge is ready; the alternative judge and human spot-check are not yet built.
6. Report all predeclared endpoints with issuer-cluster CIs, paired tests, multiplicity handling and negative results.

Do not claim economic mechanism gains until blinded holdout outcomes beat A0 under the frozen selection rule without evidence or reliability regressions. Production remains #61.
