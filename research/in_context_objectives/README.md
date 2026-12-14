# When should a language model revise its hypothesis?

[Five-page research note](Hypogen_Objectives.pdf) · [Locked protocol](PLAN.md) · [Astra](results/astra/) · [Terra](results/terra/) · [Real report review](WORKBENCH.md)

**Targeted error examples did not improve the primary outcome.** For Astra, adding counterexamples to scalar feedback increased selected held-out error from 9.22% to 9.32%. The error reduction was −0.10 percentage points, with a paired 95% interval of [−0.27, 0.00] and exact two-sided p = 0.50. Terra, a separate replication, went from 9.15% to 9.36% (−0.20 points, [−0.58, 0.00], p = 0.50). For both runs the A5 vs A6 comparison had ten tied packets and two favoring A5. This pilot establishes neither superiority nor equivalence.

**The task left little room for improvement.** The shared initial rule in A4 through A6 and R was already optimal for the given uniform distribution on 48/48 Astra and 45/48 Terra tasks. An accepted reduction in verifier mistakes may then simply transfer errors to the unseen part of the partition. We give the exact bound below, identifying it as a post-outcome analysis. Separately, [the ASML replay](WORKBENCH.md) shows how a live model adds a rival mechanism and a discriminating observation in response to structural feedback. Its score does not test the truth of financial predictions.

![Held-out and visible errors by arm and model](results/figures/overview.svg)

## Paired comparisons

Each row gives **reference error minus variant error** in percentage points. Positive values favor the variant. W / T / L counts packets where the variant wins, ties or loses. The primary analysis is Astra A5 → A6. Other rows and Terra are descriptive. Differences are computed before rounding.

| Reference → variant | Astra gain [95% interval] | W / T / L | Terra gain [95% interval] | W / T / L |
|---|---:|---:|---:|---:|
| A5 → A6 | -0.10 [-0.27, 0.00] | 0 / 10 / 2 | -0.20 [-0.58, 0.00] | 0 / 10 / 2 |
| R → A6 | -0.07 [-0.20, 0.00] | 0 / 11 / 1 | -0.07 [-0.48, 0.24] | 2 / 9 / 1 |
| A4 → A5 | +0.00 [0.00, 0.00] | 0 / 12 / 0 | +0.14 [-0.07, 0.41] | 2 / 9 / 1 |
| A4 → A6 | -0.10 [-0.27, 0.00] | 0 / 10 / 2 | -0.07 [-0.27, 0.14] | 1 / 8 / 3 |
| A0 → A6 | +0.03 [-0.24, 0.27] | 3 / 8 / 1 | +0.10 [-0.07, 0.34] | 2 / 9 / 1 |
| A0 → A1 | +0.17 [-0.07, 0.41] | 4 / 6 / 2 | +0.27 [0.00, 0.51] | 7 / 4 / 1 |
| A1 → A2 | -0.17 [-0.41, 0.03] | 1 / 7 / 4 | -0.24 [-0.61, 0.10] | 3 / 4 / 5 |
| A2 → A3 | +0.03 [-0.10, 0.17] | 3 / 7 / 2 | +0.20 [-0.20, 0.72] | 5 / 3 / 4 |
| A2 → A4 | +0.14 [-0.14, 0.41] | 3 / 8 / 1 | +0.14 [-0.10, 0.41] | 3 / 7 / 2 |

Each model returned four rules per call across 252 successful calls. Shared initial drafts are counted once here. This gives 1,152 logical proposals and 48 tasks per arm, evaluated on 2,928 held-out points. For inference the independent units are the **12 packets** of four tasks. Each paired bootstrap interval resamples those 12 packets together 20,000 times with seed 20261216. Exact two-sided tests use absolute sums of integer error differences over all 4,096 sign flips under pairwise exchangeability. No unpaired tests or pooling across models were used.

![Paired differences and bootstrap intervals](results/figures/paired.svg)

## Revision trajectories and costs

All errors below are percentages. The visible column uses the best of three on S. Test after 2 or 3 uses the earliest visible minimum so far. Last only discards earlier drafts. Accepted counts strict improvements in the incumbent over 96 task-level revision opportunities. Harmed counts accepted updates that made held-out error worse. Per-arm output tokens charge the common first draft to every arm that uses it. Total resource counts include shared work only once.

### Astra

| Arm | Visible best | Test first | Test after 2 | Test after 3 | Last only | Accepted | Harmed | Output tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A0 | 7.78 | 8.88 | 9.26 | 9.36 | 9.02 | 9 | 9 | 18,895 |
| A1 | 7.95 | 9.15 | 9.15 | 9.19 | 9.15 | 1 | 1 | 18,516 |
| A2 | 7.78 | 9.36 | 9.36 | 9.36 | 9.36 | 0 | 0 | 17,921 |
| A3 | 7.81 | 9.32 | 9.32 | 9.32 | 9.26 | 0 | 0 | 17,248 |
| A4 | 7.92 | 9.22 | 9.22 | 9.22 | 9.19 | 0 | 0 | 17,773 |
| A5 | 7.92 | 9.22 | 9.22 | 9.22 | 9.08 | 0 | 0 | 18,268 |
| A6 | 7.85 | 9.22 | 9.22 | 9.32 | 9.32 | 2 | 2 | 17,582 |
| R | 7.88 | 9.22 | 9.22 | 9.26 | 9.26 | 1 | 1 | 17,798 |

Each of A6 and R received 176 extra points across both revisions. Of these, 86 in A6 and 167 in R were new within task, excluding repeated points and the three probes. R sampled 16 actual errors. The 252 recorded successful requests used 3,603,545 input tokens (2,505,600 cached) and 125,602 output tokens, counting shared calls once.

**[One accepted regression](results/astra/regression.json)** occurred on packet 2, item a (refinancing, A6). The new card at round 3 reduced visible mistakes from 6 to 5 of 60. Its held-out mistakes went from 5 to 6 of 61. The linked file lists each observation where the decisions differed.

### Terra

| Arm | Visible best | Test first | Test after 2 | Test after 3 | Last only | Accepted | Harmed | Output tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A0 | 7.74 | 9.12 | 9.39 | 9.46 | 9.36 | 9 | 8 | 36,118 |
| A1 | 8.12 | 9.19 | 9.19 | 9.19 | 9.05 | 2 | 1 | 34,795 |
| A2 | 7.74 | 9.36 | 9.43 | 9.43 | 8.88 | 2 | 2 | 33,283 |
| A3 | 8.02 | 9.15 | 9.22 | 9.22 | 9.02 | 2 | 1 | 33,197 |
| A4 | 7.92 | 9.12 | 9.29 | 9.29 | 8.95 | 3 | 2 | 34,348 |
| A5 | 8.09 | 9.12 | 9.15 | 9.15 | 9.08 | 1 | 1 | 34,426 |
| A6 | 7.85 | 9.12 | 9.15 | 9.36 | 9.26 | 5 | 4 | 33,921 |
| R | 7.92 | 9.12 | 9.26 | 9.29 | 9.15 | 5 | 4 | 33,550 |

Each of A6 and R received 175 extra points across both revisions. Of these, 98 in A6 and 166 in R were new within task, excluding repeated points and the three probes. R sampled 16 actual errors. The 252 recorded successful requests used 3,242,430 input tokens (2,332,800 cached) and 238,304 output tokens, counting shared calls once.

**[One accepted regression](results/terra/regression.json)** occurred on packet 0, item b (refinancing, A6). The new card at round 3 reduced visible mistakes from 6 to 5 of 60. Its held-out mistakes went from 5 to 6 of 61. The linked file lists each observation where the decisions differed.

### Run record

The two runs used the locked requested aliases gpt-6.2-astra and gpt-6.1-terra at low reasoning effort through codex-cli 0.172.0-alpha.2. The runner recorded one timeout on Astra packet 4, A1, draft 3. The first technical retry succeeded. Terra's host process was interrupted after 141 recorded responses during the second stage. It resumed from the cache and regenerated only missing requests. Any in-flight usage without receipts cannot be measured. The archive retains 504 successful responses with all prompted identities checked. No answer was discarded on the basis of its score. The ASML pilot adds two separate calls. Timings sum the durations of recorded attempts. Concurrent calls overlap in wall time.

## What is optimized at inference time?

A trial starts with one of four synthetic mechanisms. Its public target is strict improvement. The model must compress it into a three-integer operating hypothesis. If the future input $x$ falls below the split $s$, the other observation $y$ must reach $l$ for the hypothesis to predict improvement. Otherwise it must reach $r$. The scorer measures the fraction of wrong decisions on a set $D$.

$$
h(x,y)=\mathbf{1}[y\ge t_h(x)],\qquad
t_h(x)=\begin{cases}l & x<s \\ r & x\ge s\end{cases},\qquad
L_D(h)=\frac{1}{|D|}\sum_{u\in D}\mathbf{1}[h(u)\ne\mathbf{1}[f(u)>0]].
$$

The model is frozen. For A5 and A6, its next input depends on the measured error of its **last** proposal. The external selector retains the **earliest minimum** on $S$ over all proposals so far, including the first. Rejecting a proposal for selection does not erase it from revision context.

$$
h_{t+1}\sim p_\theta(\cdot\mid x_{\mathrm{task}},h_t,F_t),\qquad
\hat h_t=\arg\min_{h\in\{h_1,\ldots,h_t\}} L_S(h).
$$

| Arm | Generation context | What the comparison changes |
|---|---|---|
| A0 | Three independent native draws | Common best-of-three baseline |
| A1 | Verbal guidance and last draft | Instructions plus self-revision |
| A2 | A1 and the equation | Explicit symbolic form |
| A3 | A2 and two solved examples on different mechanisms | Few-shot in-context learning |
| A4 | A2 and three fixed computed points | Calculations without demonstrations |
| A5 | A4 and the prior error count out of 60 | Scalar objective feedback |
| A6 | A5 and up to two observed mistakes | One false positive and one false negative if available |
| R | A5 and equally many uniformly drawn points | Controls the number of labels at each revision |

A4, A5, A6 and R use the same initial draft. A6 picks the largest absolute effect in each error category. R learns the resulting count and samples uniformly. It can draw a targeted point by chance. The count can itself convey information about A6. The two controls match the number of extra labels. Repeated points, incidental errors in R and token budgets are reported separately. Only A3 gets two fixed solved demonstrations. A6 receives error examples in the format of extra exact point evaluations, with no explicit mistake-type tag.

### Why selection can undo a better proposal

Let $P$ be the set of three proposals, $\mathcal H$ the 1,440 legal rules, and $\hat h$ the rule selected by visible error. Both terms below are nonnegative. The oracle and test-optimal proposal appear only during analysis.

$$
L_T(\hat h)-\min_{h\in\mathcal H}L_T(h)
=\left[L_T(\hat h)-\min_{h\in P}L_T(h)\right]
 +\left[\min_{h\in P}L_T(h)-\min_{h\in\mathcal H}L_T(h)\right].
$$

The first term is the **selection gap**. The second is the **proposal gap**. Adding proposals cannot increase the second term. The first can increase because the selector observes a different sample. Comparing raw last drafts, the selected drafts and an additional analytic selector tests different parts of this process.

![Proposal and selection gaps above the unattainable test oracle](results/figures/gaps.svg)

### What a numerical method can solve

Each effect increases with $y$. At each $x$, define $k(x)$ as the number of nonpositive outcomes among the eleven possible values of $y$. A threshold $t$ then incurs exactly $|t-k(x)|$ mistakes. For fixed $s$, the optimum under the known uniform distribution is a median of each side’s thresholds. The ten possible splits suffice. Scanning in increasing order and taking lower medians implements the lexicographic tie rule. [The implementation](analysis.py) checks the minimum and chosen rule against enumeration for every event.

| Solver | Information used for selection | Visible S | Held-out T | Whole grid |
|---|---|---:|---:|---:|
| Empirical risk minimizer | 60 labels in S | 6.08% | 13.93% | 10.04% |
| Median solver | Public equation and uniform support, no split membership | 8.02% | 9.12% | 8.57% |
| Test oracle | 61 labels in T, diagnostic only | 13.85% | 6.73% | 10.26% |

The full-domain solver also yields an exact identity. For an update, let $d_D$ equal mistakes before minus mistakes after on $D$. Then $d_T=d_{S\cup T}-d_S$. A strictly better visible score harms the held-out set exactly when the reduction in visible mistakes exceeds the reduction over the entire grid. The analytic selector in [diagnostics.py](diagnostics.py) uses the full-domain count on the **same** three proposals. This is an exploratory diagnostic with access to the exact mechanism, separate from the locked primary comparison.

## How much room was there to improve?

**Exploratory, added after the Astra outcomes.** The hidden oracle can pick a rule tailored to T. Its proposal gap overstates the room for improvement on the *actual uniform distribution* when many rules have equal total loss. We therefore checked the whole grid and counted initial rules that attain its global minimum.

Let $M_D$ count mistakes, $U=S\cup T$ be a disjoint union, $h_0$ the initial card, $h$ the selected one and $m^*=\min_g M_U(g)$ in the fixed class. Let $H=M_U(h_0)-m^*$ denote remaining possible improvement and $E=M_U(h)-m^*$ the final excess. Define the gain in counts $G_D=M_D(h_0)-M_D(h)$. Additivity across the partition gives the following identity.

$$
G_T=H-G_S-E\le H-G_S.
$$

**Consequence.** If the visible improvement exceeds the initial room for improvement, held-out harm is certain. In particular, from any globally optimal first card, every strictly accepted visible improvement increases held-out mistakes by at least the visible reduction. This is a counting result for a fixed class, common labels and a complementary split. It is independent of the generator. It does not imply a general law for new, independently sampled deployments. In open-ended work the true optimum is rarely known.

| A6 run | First draft globally optimal | Initial excess H | Visible gain | Final excess E | Held-out gain |
|---|---:|---:|---:|---:|---:|
| Astra | 48 / 48 | 0 | 2 | 1 | −3 |
| Terra | 45 / 48 | 3 | 8 | 2 | −7 |

Entries after the first count are sums of mistakes over the 48 tasks. [Astra](results/astra/headroom.csv) and [Terra](results/terra/headroom.csv) also report all controls. The [code](ceiling.py) checks the equality event by event.

**A concrete failure.** On Astra packet 8, item a, $f(x,y)=\min(10+x,18)(11+y)-228$. The first two drafts proposed $(4,9,3)$. The final draft proposed $(3,10,3)$. The visible score approved the update. It improved from 5 to 4 errors on S, but increased from 9 to 11 on T. Here $H=0$, $G_S=1$, $E=1$, hence $G_T=-2$.

![Astra A6 changes its split and threshold. Visible errors fall while held-out errors rise.](results/figures/example.svg)

### A fixed-pool alternative

The following numbers are **held-out error percentages**. Choose once by visible mistakes and once by the analytical full-domain loss of each proposed card. The latter uses the known mechanism and distribution, with no access to partition membership. This is a post hoc selector comparison with frozen proposals. New calls would be required to establish how a different signal changes generation.

| Arm | Astra visible → analytic pick | Different rules | Terra visible → analytic pick | Different rules |
|---|---:|---:|---:|---:|
| A0 | 9.36 → 8.95 | 8 / 48 | 9.46 → 9.08 | 8 / 48 |
| A1 | 9.19 → 9.15 | 1 / 48 | 9.19 → 9.08 | 2 / 48 |
| A2 | 9.36 → 9.36 | 0 / 48 | 9.43 → 9.26 | 2 / 48 |
| A3 | 9.32 → 9.32 | 0 / 48 | 9.22 → 9.12 | 2 / 48 |
| A4 | 9.22 → 9.22 | 0 / 48 | 9.29 → 9.05 | 3 / 48 |
| A5 | 9.22 → 9.22 | 0 / 48 | 9.15 → 9.05 | 3 / 48 |
| A6 | 9.32 → 9.22 | 2 / 48 | 9.36 → 9.05 | 6 / 48 |
| R | 9.26 → 9.22 | 1 / 48 | 9.29 → 9.05 | 6 / 48 |

## Reproduce and audit

The [protocol](PLAN.md) was [pushed first](https://github.com/ChiShengChen/hypogen-event-research/commit/261e2ab317ad78a63508008915f495691fb99c25). [The next lock](https://github.com/ChiShengChen/hypogen-event-research/commit/7a5023f6fb2266ba890ef7aa14e39f6eebcf2a0b) records the schema, code and SHA-256 digests of the packet bank and call schedule. The public receipts contain only final structured answers, request identities, prompt digests, CLI and model metadata, usage, durations and retry status. Input prompts are stored losslessly via deterministic reconstruction from the locked design, seeds and preceding answers. Replay verifies all digests before scoring. No prompt includes test-set membership. The disclosed mechanisms make the signs at arbitrary points computable, including points on T.

From the repository root with the app dependencies installed, use Python 3.12 and the research dependencies below. Offline replay needs no inference credentials.

```bash
cd research/in_context_objectives
python -m pip install -r requirements.txt
python runner.py astra --export /tmp/hypogen-prompts-astra
python runner.py terra --export /tmp/hypogen-prompts-terra
python analysis.py astra terra
python diagnostics.py astra terra
python ceiling.py astra terra
python example.py
python figures.py
python asml.py
python -m pytest -q test_design.py
(cd ../.. && python -m pytest -q tests/test_objective.py)
```

For the optional [PDF](Hypogen_Objectives.pdf), run `python note.py` with Liberation fonts under `/usr/share/fonts/truetype/liberation`. To replicate live, run `python runner.py astra --live --folder /tmp/new-astra --workers 2` with a configured Codex CLI and inference quota. Use separate empty folders per alias. This makes **252 scored requests per alias**, plus at most two technical retries per failed request. New responses can differ. Keep fresh receipts separate from the committed archive.

| Files | Contents |
|---|---|
| [design.py](design.py), [lock.json](lock.json), [runner.py](runner.py), [infer.py](infer.py) | Instance generation, prompt policy, schema, reproducibility checks and isolated structured calls |
| [Astra receipts](results/astra/), [Terra receipts](results/terra/) | Three stage files each, summary, paired tests, packet and family counts, all 1,152 logical card proposals per model, token usage and an example of a held-out regression if observed |
| [solvers.csv](results/solvers.csv) | The empirical, analytic and unattainable test optima per task |
| [WORKBENCH.md](WORKBENCH.md), [ASML audit](results/asml.json) | Separate structural review, two live revisions, model responses and source provenance |

### Limits and next study

This pilot has 12 packet pairs, four synthetic templates, one seed for the environment and one realized sequence of calls per model. Alias revisions can change, training contamination of historical cases cannot be excluded, and nominally equal call counts do not equalize tokens. Model weights are untouched. The [ASML workbench example](WORKBENCH.md) validates data flow and structural repair. It has no held-out outcome score. The next confirmatory study should use unseen mechanism families and independent events, a fixed token budget, repeated runs, direct optimization baselines and a separately adjudicated outcome with dated evidence. Treat results outside the specified primary contrast as exploratory.
