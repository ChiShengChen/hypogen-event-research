# Can verifier feedback improve conditional hypotheses beyond selection?

**Pre-outcome protocol · 2026-12-15 (Taipei) · base d1179f5.** This file and the README chapter precede implementation and inference. Keep this version intact. Later deviations, failures and any exploratory analyses belong in the results. A Git timestamp is an ordering record, not independent registration.

## Question and closest work

An event analyst needs a compact claim that will make a decision once a future observation is known. Does a verifier's counterexample improve such claims on **unseen** observations after giving the same best-of-three selection to the comparison groups? Freeze the language model. No gradient update, no external search in model calls. Distinguish demonstrations from formulas and verifier feedback.

- [Brown et al.](https://arxiv.org/abs/2005.14165) motivate demonstrations. [PAL](https://arxiv.org/abs/2211.10435) motivates separating calculation from generation.
- [Self-Refine](https://arxiv.org/abs/2303.17651), [CRITIC](https://arxiv.org/abs/2305.11738) and [OPRO](https://arxiv.org/abs/2309.03409) surround the feedback mechanism. [Intrinsic self-correction](https://arxiv.org/abs/2310.01798) motivates a no-verifier revision control.
- [Counterexample Guided Learning in the Large](https://arxiv.org/abs/2606.11521) already contrasts verifier feedback with additional data. We make no priority claim for this loop. Our proposed test isolates **bounded rule capacity, selection and generalization** under exact counterfactual accounting. A numerical solver is a required baseline. An improvement over an LLM alone does not establish usefulness against direct optimization.

## Locked diagnostic

Use 12 independent packets, each with one synthetic event of each type, 48 tasks total. Seed 20261215. Generate integer coefficients and randomized row order from this seed, keep all methods paired within packet. Use the same alias gpt-6.2-astra as the previous audit with low reasoning effort, structured response only, fresh sessions, no tools. If the service rejects that setting, log the error, use medium or the first working alias in gpt-6.1-terra, CLI default order for the *whole* experiment. Retry technical failures only, at most twice per request after setup. A complete second-model run, if possible, is a descriptive replication. Never impute a missing arm with a script or a different model.

**Inputs.** Future public indices $x,y\in\{0,\ldots,10\}$ have uniform joint mass. Define the response as strict improvement $z=\mathbf1[f(x,y)>0]$. Constants are disclosed. Use these four templates, varying their coefficients per packet. They are simplified counterfactual worlds, not issuer forecasts.

| Family | Improvement $f$ | Interpretation |
|---|---|---|
| Supply | $(a+x)(b+y)-k$ | shipped units times contribution less fixed outlay |
| Outsourcing | $k-(a+x)(b-y)$ | avoidable overhead less volume times external cost premium |
| Refinancing | $a(b+y)-c(d-x)-k$ | old interest saved less new interest and fees, in consistent scaled units |
| Compute | $\min(a+x,c)(b+y)-k$ | completed jobs times saving, clipped by capacity, less overhead |

Use positive integer coefficients with $b>10$ in outsourcing and $d>10$ in refinancing. Sample $k$ so both signs occur and each task has 25–75% strict improvements on the full grid. Reject degeneracy before any inference. Use no fitted labels from earlier Hypogen experiments. Randomly partition each task into 60 verifier points $S$ and the remaining 61 held-out points $T$. Their memberships and test outcomes are withheld from the LLM. Model inputs specify the rule-generating mechanism, so this tests approximation/generalization under constrained communication, not discovery of a hidden law. Seal instances, prompt templates, schedules and scorer code before running the first scored call. No tuning on responses.

**Hypothesis space.** Write a three-integer card $(s,l,r)$ with $1\le s\le10$, $0\le l,r\le11$. The claim is that the event benefits the target iff $y$ reaches a threshold conditional on $x$.

$$
h(x,y)=\mathbf1[y\ge l\,\mathbf1[x<s]+r\,\mathbf1[x\ge s]],\quad
L_D(h)=|D|^{-1}\sum_{(x,y)\in D}\mathbf1[h(x,y)\ne z(x,y)].
$$

An out-of-domain program is invalid. A threshold of 11 never triggers, 0 always triggers within its branch. Every nonmatching observation falsifies the card there. This restriction makes the feedback unambiguous and allows exhaustive search over 1,440 cards. General open-language quality is out of scope for this score.

## Interventions

All arms get the same task semantics in words, schema, model, answer format and three proposal opportunities. A0 gets independent redraws. A1–A6 see their own preceding draft on the last two calls. Do not mix siblings' answers. A4/A5/A6 and the extra control R share the identical first draw, including the same three **fixed** calculation probes on $S$. No later communication across arms. A4 onward do not use demonstrations. A3 and A4 are branches from A2.

| Arm | Information in generation | Contrast |
|---|---|---|
| A0 | Native request, independent samples | first draw and best of three |
| A1 | Additional verbal reasoning and revision guidance | instructions and self-revision |
| A2 | A1 plus explicit equation | symbolic representation |
| A3 | A2 plus two fixed solved examples on unrelated coefficients | demonstrations |
| A4 | A2 plus three exact, preselected input/output calculations | external calculation |
| A5 | A4 plus scalar mistake count on $S$ after each draft | objective feedback |
| A6 | A5 plus up to one false positive and one false negative from $S$ per revision | targeted counterexamples |
| R | A5 plus the same number of labels as A6 at each step, uniformly sampled without inspecting R errors | controls additional examples |

A6 returns the largest absolute effect among each type of mistake, breaking ties lexicographically. R can sample a mistake by chance. The witness budget is determined by A6 and need not be exhausted. Each arm has exactly three evaluations even at zero loss. Keep the **earliest minimum** $L_S$ among the three for every method and report last-only and first-draw results as diagnostics. Show consumed tokens separately, since equal rounds do not imply equal tokens. Interleave independent calls in seed-shuffled order within each stage. Cache the schema, user payload, final predictions, alias, usage, elapsed time and failures, excluding credentials, private reasoning and session IDs.

## Analysis and falsification

Primary comparison is $\Delta=L_T(A5)-L_T(A6)$, in percentage points of held-out error, averaging four tasks within each independent packet and then weighting packets equally. Positive favors A6. Report two-sided 95% percentile interval (20,000 paired packet bootstrap samples, seed 20261216) and exact two-sided paired sign-flip test on packet differences, enumerating $2^{12}$ swaps, conditional on exchangeability. Require a strictly positive interval and $p<0.05$ for a positive primary result. Report R, A4, A0 and adjacent comparisons descriptively, with no post hoc change of primary, no pooling across models. Check R before attributing an advantage specifically to targeted examples. If any packet lacks paired results, label the run incomplete, show counts and suppress confirmatory claims. With 12 clusters the study is a pilot.

**Controls and theory.** Compare exact empirical risk minimization on $S$ (lexicographic ties) and an unattainable test oracle. For a pool $H_t$ of proposals, let $h_S^t$ minimize visible loss and $h_T^t$ minimize hidden loss. For a common finite class $\mathcal H$,

$$
L_T(h_S^t)-\min_{h\in\mathcal H}L_T(h)
=\underbrace{L_T(h_S^t)-L_T(h_T^t)}_{\text{selection gap}}
+\underbrace{L_T(h_T^t)-\min_{h\in\mathcal H}L_T(h)}_{\text{proposal gap}}.
$$

Both terms are nonnegative by set inclusion and minimization. Expanding the pool cannot increase the minimum training error or the proposal gap, but may increase the selection gap. Report these separately, plus visible vs hidden trajectories. The held-out oracle participates only in analysis. Archive a counterexample to monotone test improvement if present. An exact solver beating all models is a meaningful outcome.

## Workbench translation and limits

Add an **opt-in** path that operates on the full eligible V12 pool, preserves the frozen parent and original order, uses a deterministic objective to select cards and sends item-level defects back to the model for bounded revisions. Keep a before/after trace and reject unsupported references or numbers. The visible structural checks are proxies, not a proof that text is true. Replay an existing ASML snapshot and test failure handling. Keep this engineering pilot separate from the controlled grid outcomes. No automatic production rollout or claim of trading gain. A future ICML study needs independent real tasks, larger numbers of independent units, model versions, matched token budgets, a strong non-LLM solver and external validation of real hypothesis quality.
