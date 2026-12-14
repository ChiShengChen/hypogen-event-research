# V4. Can the direction of an error guide operator discovery?

15 December 2026 in Taipei. This repository log predates the 36 evaluation functions' sampling. It is not an independent registration. The input tables and prompt lengths were inspected before lock. A development run on six separate functions from V3 used 200 input positions and 24 draws, three variants each. Llama achieved zero exact responses out of 18 and Qwen achieved one. We therefore expect floor effects. We chose a provided draft to guarantee a useful starting structure in every comparison, added a residual-only variant, and set the study input budget from the longest prompt. No further tuning on these targets.

## Paired construction

Use the 18 triples in tasks.py. The two functions in pair j are h+w and h−w. The draft h is a deliberately informative component of each function. Use four two-cycles of a coordinate involution that reverses the sign of w, shuffled together, as the eight visible inputs. Require varied corrections and unique targets among the 36 on each panel. No match by full-grid behavior to any V3 target. Score exact equality to tolerance 1e−9 on the other 281 points in the integer square [−8,8]^2 (73 interpolation, 208 extrapolation). Count invalid submissions as misses. Do not reveal operators, the pair construction, other targets or held-out labels to the generator. All comparisons use open Python expressions under a bounded numeric evaluator. This tests controlled repair with an externally provided draft, distinct from V3 self-revision.

## Fixed-budget interventions

Two open-weight frozen CPU Q4_K_M models, Qwen2.5-Coder-1.5B-Instruct and Llama-3.2-1B-Instruct, complete one function each per task and condition. Use an independent context per sequence, top 32 and temperature 0.65. Use the same sampling stream within a model and target, distinct streams across targets. Each call has 152 native input positions including visible spaces and the prefix plus 24 actually sampled tokens, scored up to the first line or end token. No best of multiple answers or retries. Report realized answer lengths and check native token IDs. Equal allocation does not control FLOPs or text length.

- F sees only the eight observations.
- C also sees h and its sum of squared errors.
- G further sees the true signed residuals, target minus draft.
- P has the same field with every sign reversed. It is the exact vector of the paired alternative. Its histogram, squared norm and unpadded prompt length match G.
- R sees an F-style table whose labels are residuals. An external fixed rule adds its proposed correction to h. This changes how the problem is represented and supplies arithmetic outside the model. Do not attribute this scaffold to the model. Report separately. The LLM never sees a menu of operators.

Primary evidence for benefit requires G beating both P and C on exact recovery. Average both signs and both named models within each pair. Resample the 18 pairs within the three strata, six per stratum, 50,000 times with NumPy seed 412154. Require lower endpoints above zero in both two-sided 97.5% percentile intervals, with positive differences on both families for a cross-family claim. Intervals describe sensitivity to these curated pairs. Also report paired sign counts, point accuracy, the fraction matching the opposite target and successful G repairs where F fails. Distinguish syntactic introduction of operations absent from h from behavioral recovery. Never infer a population of models. F and R, sufficiency of scalar information and all further diagnostics are descriptive.

## Independent hosted capability check

Use 12 fresh Codex subagents with no inherited conversation. Instruct each to use no tools or files. Each gets one packet of 12 tasks. Three blocks of 12 tasks each, four packets per block, cyclically balanced F/C/G/P, three items per condition per packet, identical item order within block. No agent sees both signs of a pair. Preserve original text and score the numbered expression for each item, with no resampling. Check prompt transcription and record any deviations. These are separate hosted responses, with unobserved token consumption, version and within-packet dependence. They cannot enter the fixed-budget estimand or its intervals. Report descriptive outcomes only. Do not pool the samples. No claim of model superiority based on the two protocols.
