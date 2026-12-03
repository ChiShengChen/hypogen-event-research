# Scope-matched evidence check ablation

Use the six exposed cases from the generation-depth pilot. Preserve the prior Hypogen outputs as the paired control. Append this single rule to the treatment generation policy:

> Before finalizing, match the observable to the exact scope of the proposed economic or operating consequence. If a public check can only identify an intermediate step, narrow the hypothesis to that step or choose a feasible check of the full consequence. State which observed result would distinguish the claim from its strongest alternative and what would leave it unresolved.

One treatment generation session and two model review sessions, with reversed per-case answer order across reviews. All 12 outputs satisfy the shared 140-word cap. Same ten rubric axes, fixed inputs and six-case denominator. Per-reviewer totals across six cases:

| Review | Prior Q /72 | New Q /72 | Prior D /48 | New D /48 |
|---|---:|---:|---:|---:|
| 1 | 65 | 72 | 45 | 48 |
| 2 | 65 | 72 | 44 | 48 |

Both reviewers' paired mean differences met the exploratory +0.5 gate on each metric. Quality +7/6 in each review, depth +3/6 and +4/6. The work sessions were reused and the control had been generated earlier. Judges gave the treatment maximum scores throughout. No direct-Astra arm or actual evidence acquisition in this ablation. A narrower observable can improve verifiability while reducing economic reach. Validate out of sample and check usefulness to the original research goal and actual evidence updates before promotion.

A private 74-file development replay bundle includes previous and current raw packets, responses, mappings and ratings with an internal digest manifest. Bundle SHA-256: 7a8ee3c53352a82df9bc97dfdb057ba9d51078619c4cc2ded5e6f905d060ba12. Provider snapshot, token and cost telemetry unknown.