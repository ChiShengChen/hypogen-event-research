# Question-only controlled revision on the original Discovery cohort

Two continued gpt-6.2-astra editor sessions each handled three cases per condition. Each case used different editors for generic and access-aware revision. Both received identical evidence, identical hypotheses and the same starting question. Each delivered one question of at most 420 UTF-8 bytes per case. The original questions serve as an unedited anchor. Two continued reviewers rated 18 anonymous questions each on the four Discovery D axes. Reviewer familiarity, stylistic cues and one edit per cell limit generalization. No external paid calls; provider usage is unavailable.

| Method | D review 1 /8 | D review 2 /8 | Mean D /8 | Mean feasibility /2 |
|---|---:|---:|---:|---:|
| original | 8.00 | 8.00 | 8.00 | 2.00 |
| generic | 7.33 | 7.50 | 7.42 | 1.75 |
| access | 7.17 | 7.33 | 7.25 | 2.00 |

| Case | D gain over generic | Feasibility gain over generic |
|---|---:|---:|
| DV01 | -1.00 | +0.00 |
| DV02 | -0.50 | +0.50 |
| DV03 | +1.00 | +1.00 |
| DV04 | -0.50 | +0.00 |
| DV05 | +0.00 | +0.00 |
| DV06 | +0.00 | +0.00 |

Access minus generic: review 1 D -0.17, feasibility +0.33; review 2 D -0.17, feasibility +0.17.
Prespecified diagnostic criterion (D gain >=0.5 and no feasibility regression in both reviews): False. The original four-arm production decision is unaffected. Hypotheses were held fixed; Q was not re-rated. These cases had previously been used for mechanism selection. The access rule was developed on the separate second cohort.

Replay with python replay.py pack followed by python replay.py score. The archive contains source-linked case packets, exact starting answers, editor instructions and edits, both blind ballots, maps, reasons and hashes.

Mean discrimination was 1.33/2 for access-aware revision, 1.67/2 for generic revision, and 2/2 for original questions. Keep the access instruction experimental. Replay SHA-256 `e2fe01868f80ba04238400fe58f503e1a8eccf17fe569f358161d0777f88dd90`.
