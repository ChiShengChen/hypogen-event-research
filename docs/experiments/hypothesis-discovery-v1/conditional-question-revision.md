# Conditional question revision on six frozen cases

One continued Astra Work session selected keep or revise for each case from the original question, hypotheses and evidence. It was instructed to inspect only that packet. It had prior experience generating answers on the cohort. The selector saw neither replacement questions nor scoring records in the packet. Selection preceded joining decisions to archived question scores. The experiment designer already knew the anchor reached the ceiling. This is a retrospective diagnostic; the six decisions share one batch. Internal compute and provider snapshot were unavailable. No external paid calls.

| Policy | D review 1 /8 | D review 2 /8 | Mean D /8 | Mean feasibility /2 |
|---|---:|---:|---:|---:|
| original | 8.00 | 8.00 | 8.00 | 2.00 |
| generic | 7.33 | 7.50 | 7.42 | 1.75 |
| access | 7.17 | 7.33 | 7.25 | 2.00 |
| selector | 8.00 | 8.00 | 8.00 | 2.00 |

| Case | Decision | D gain vs keep R1 | D gain vs keep R2 |
|---|---|---:|---:|
| DV01 | keep | +0 | +0 |
| DV02 | keep | +0 | +0 |
| DV03 | keep | +0 | +0 |
| DV04 | keep | +0 | +0 |
| DV05 | keep | +0 | +0 |
| DV06 | keep | +0 | +0 |

Routed edits: 0/6; improved 0, tied 0, worsened 0 by two-review case mean. Prespecified diagnostic criterion: False.

The frozen original scored 8/8 on every case in both ballots. This cohort can reveal unnecessary edits and their cost. It has no headroom to demonstrate a beneficial edit. No new full-generation comparison against direct Astra was performed.

Reproduce by extracting the archive and running python question-trigger/replay.py.

## Secondary routing check

All six previously written generic revisions became starting questions. A different continued Work selector applied the same instruction. A revise decision selected the existing access-focused alternative, originally written from the common base. This checks routing among stored variants. It does not test a new rewrite of a generic draft. The designer knew the historic scores. Each starting question had the same hypotheses as its alternative.

| Case | Decision | D gain vs generic R1 | D gain vs generic R2 |
|---|---|---:|---:|
| DV01 | keep | +0 | +0 |
| DV02 | revise | +0 | -1 |
| DV03 | revise | +1 | +1 |
| DV04 | revise | -1 | +0 |
| DV05 | revise | +0 | +0 |
| DV06 | keep | +0 | +0 |

| Reviewer | Keep all D | Conditional D | Conditional feasibility | D gain |
|---|---:|---:|---:|---:|
| 1 | 7.33 | 7.33 | 2.00 | +0.00 |
| 2 | 7.50 | 7.50 | 2.00 | +0.00 |

Secondary criterion passed: False.

Replay SHA-256 `0afeee1dda985f163e0054a3ca5ef228184218778a1d98c7fccb72b50fadd437`.
