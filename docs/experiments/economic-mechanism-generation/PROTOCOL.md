# Economic Mechanism–Grounded Hypothesis Generation: preregistration v1

Status: **proposed / not executed** (2026-12-07). Production remains fixed at [#61](https://github.com/ChiShengChen/hypogen-event-research/pull/61). This file specifies a falsifiable experiment, not a demonstrated improvement.

## Research question

Given a timestamped corporate event and exactly the same point-in-time evidence, can a generation-only intervention produce hypotheses that identify an **incremental economic mechanism** and the **correct counterfactual baseline**, yielding better blind top-one choices than native responses or the #61 generator?

The causal estimand is a **paired difference in blind preference**, conditioned on a fixed event sample, fixed backbone and fixed selection operator. No investment returns are inferred.

## Why change generation?

[#72](../top-one-four-backbones/README.md) compared #61 top-one with native answers on 24 events × four backbones. #61 trailed native in all four. [#73](../frozen-top-one-reselection/README.md) found 31 of 96 frozen candidate pools with a strict observed winner, 17 best ties, and 48 all-loss pools; a blinded reselector recovered 14 of 20 missed winning pools but its scores remained below parity. This does not establish that **all generated** hypotheses are weak: it only audits passed and visible shortlist candidates.

[#74](../terra-19-case-audit/findings.md) audited 19 Terra all-loss pools: restoring the public check to 16 fixed mechanisms improved their presentation vs the original card (12 wins / 4 ties), but all 19 still lost to native. Retrospectively classified gaps were item-level attribution (6), management attribution (5), financing/runway (4) and accounting scope (4). Treat these categories as **development diagnostics**, never use them to construct the held-out test labels.

## Economic causal bridge (do not fill unavailable values)

For a hypothesis h and a specified time horizon T, represent:

- **Treatment/event** E, decision-maker and counterfactual E=0; identify other simultaneous events.
- **Economic unit**: product, customer, plant, contract, project, financing tranche, quarter, accounting scope.
- **Financial bridge**: mechanism and signed effects on realized quantity Q, price P, mix, variable cost VC, fixed cost FC, financing cost I, tax and diluted shares S.
- **Baseline** B: the relevant *before-event or no-event* business-as-usual forecast, already-announced capex, maturity replacement, contracts and secular trends; name source and as-of date.
- **Observable discriminator**: one public measurement whose expected sign/timing differs between h and a credible rival.
- **Uncertainty and falsifier**: unsupported links, thresholds, and an alternative explanation which could yield the same aggregate metric.

Identity, when compatible units exist:

\[
\Delta R=\sum_i(P_{i,1}Q_{i,1}-P_{i,0}Q_{i,0}),\quad
\Delta OP=\Delta R-\Delta VC-\Delta FC,\quad
\Delta NI\approx(\Delta OP-\Delta I)(1-t),\quad
\Delta EPS=NI_1/S_1-NI_0/S_0.
\]

These are **accounting bridges**, not causal identification by themselves. Price and quantity movements must be decomposed at an appropriate grain; a funding announcement is not automatically incremental investment; new debt is not automatically new profit; net proceeds require comparison to cash burn for runway. If no defensible denominator, unit or baseline exists, the model must output **unknown / qualitative hypothesis**, not fabricate a numeric delta.

For each hypothesis, require a structured trace:
`event → affected unit → change relative to baseline → cash/profit channel → public discriminator → failure condition`.

## Generation-only intervention

**A0 — unchanged #61**: frozen generator, validation, candidate count, token and call budget, shortlist and top-one selection.  
**A1 — structured bridge prompt**: same backbone and budget, explicitly request event unit, pre-event baseline, incremental transmission, rival explanation and falsifier. No extra evidence.  
**A2 — contrastive mechanism search**: generate paired explanations (incremental vs substitution/displacement), ask which single public observable separates them, then produce the same number of deliverable candidates. Keep validation and selection identical.  
**A3 — accounting/conservation constraints**: A2 plus checks for financing versus operations, gross versus net, per-share dilution, time-window consistency, and known-vs-unknown denominator. All checks must report abstentions and false rejects.  

A1/A2/A3 are proposed arms; do not silently change the scorer, the judge or the rendering schema. Store pre/post-validation candidate counts and rejection reasons to separate **generation** from **validation/filtering**.

## Proposed measurement

1. Freeze #61 and the full previous source/filing extraction pipeline; record commit SHA, source URLs, timestamps and hashes. Define an independent fresh sample **before** generating any arms. Use issuer-level splits; exclude #72–74 events from the held-out set.
2. Pilot with 12 development events (stratify financing, price/demand, project/operations, M&A/accounting and management; mark ambiguity); tune only here. Then seal **at least 48 new issuer-events** for the primary holdout, ideally 12 per backbone. Larger replication is required before a general claim.
3. Within each backbone (Astra, Terra, Luna, Sol), run paired A0/A1/A2/A3 and native top-one under a fixed call/token ceiling. Incurred tokens, actual spend, latency, delivery and retries are part of the endpoint. Use independent sessions with no cross-arm visibility.
4. Keep original #61 selector unchanged as the primary top-one protocol. Independently measure candidate-pool coverage with blind per-candidate comparisons as a *diagnostic*, not as deployment performance. Where the validation step rejects generated hypotheses, archive rejects and compare pre-filter to post-filter coverage.
5. Pre-register blind ballot fields and length bounds, balanced left/right position and adjudication of conflicting positions. Prior studies used an automated Sol judge; add at least a blinded human spot-check and an independent alternate judge to estimate judge dependence. Do not inflate N by counting both position ballots as independent events.
6. Primary endpoint: A1 vs A0 on same-backbone event-level preference score, plus A1 vs native parity. Keep A2/A3 explicitly secondary with multiplicity adjustment. Distinguish feasibility and incremental-vs-baseline economics from text style.
7. Secondary: supported-mechanism coverage at candidate level, explicit baseline rate, correctly scoped metric, identifiable public discriminator, contradictory numbers per card, hallucination/unsupported causal leap, abstention, cost and P50/P90 latency. Score each criterion independently and blind to arm.
8. Use cluster bootstrap by issuer for 95% CIs and paired randomization/sign tests for the primary outcome; adjust across backbones and secondary arms (Holm). Report win/tie/loss, paired differences, judge disagreement, missing output and sensitivity to source completeness. Never claim improvement from a CI spanning zero.

## Acceptance gate

Do not switch production by default. Advance an arm only if (i) held-out top-one advantage vs A0 is supported with pre-registered uncertainty control, (ii) no degradation in evidence faithfulness, output availability or serious false attribution, (iii) costs and latency are acceptable under a budget fixed in advance, and (iv) improvements persist under an independent judge/human audit. Be clear whether **native parity** is reached; beating A0 alone is not the final objective.

## Worked archetypes from the historic failure audit (illustrative only)

| Event | Wrong shortcut | Required counterfactual comparison |
|---|---|---|
| Debt issuance | new cash ⇒ higher operating profit | **net** financing after maturities/replacement; incremental project versus already funded plan; incremental interest vs retired debt cost |
| ATM/equity issuance | gross proceeds ⇒ net value creation | proceeds net of fees divided by same-period cash burn; EPS dilution and runway |
| Factory expansion | nominal nameplate ⇒ recognized revenue | constrained throughput and actual sell-through; incremental output relative to previously published ramp and displaced capacity |
| Price announcement | announced price ⇒ realized uplift | realized net price × matched volume, elasticity, mix and trade/customer concessions |
| Executive change | new leadership ⇒ next-quarter profit | date of actual decisions versus trends and plans before tenure; attributable changes in comparable units |
| Real-estate acquisitions | higher gross rent ⇒ higher profit | same-property NOI after incremental property expenses, financing, tenant concessions and disposal |

## Threats and non-claims

Historical filings may be known in pretraining; disclosure extraction may omit a schedule or table; one judge may prefer longer hypotheses; extra fields may win on presentation alone; stronger prompts may consume more output budget. Perform source-repair sensitivity and fixed-presentation ablation. The evidence supports **a need to test generation**, not proof that any particular bridge prompt will work. All past 19-case tags are post hoc and must not be used as fresh held-out outcomes.

## Reproducibility checklist

Store: design seal + exact commits; issuer and filing inclusion log; source SHA-256; full prompts and model settings; all generated candidates pre-/post-validation; first selected IDs; blind cards and swapped ballots; judge rationale; model receipts/retries; per-case rubric and raw adjudications; scripts to rebuild all tables. Add results only after they exist.

## References in this repository

- [#72 top-one four-backbone benchmark](../top-one-four-backbones/README.md)
- [#73 selection and coverage audit](../frozen-top-one-reselection/README.md)
- [#74 Terra 19-case failure audit](../terra-19-case-audit/README.md)
- [Methods and figures](../../methods/2026-12-07/Hypogen_Methods.md)
