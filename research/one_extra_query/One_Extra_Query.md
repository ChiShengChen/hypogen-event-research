# The Price of an Exact Worst-Case Budget

**Research note and CPU pilot · 15 December 2026**

Can one extra allowed query reduce the average number of measurements from logarithmic to constant, while every admissible input is still classified correctly?

The result below is a proof draft for the sparse signed integer problem. It relies on the two-answer argument in [the current Hypogen manuscript, PR 109](https://github.com/ChiShengChen/hypogen-event-research/blob/eb8b55a9189fe2a9fc5c5d71166318a162fa763d/research/adaptivity_threshold/paper/depth.tex). The new argument, pilot and numerical checks are separate from that PR. Priority and generalization to unrestricted triples remain open.

## 1. Model and claim

Three integer coordinates have magnitude at most $K$, absolute sum at most one, a unique absolute winner, and at least one zero coordinate. The zero's identity is unknown. A question tests one coordinate or its absolute value against a real threshold. We require a correct deterministic answer on the entire promise set, even when some inputs have zero probability under the test distribution.

Every input is a permutation of $\pm(v,1-v,0)$ with $1\le v\le K$. Let $V$ be the winning magnitude, $T$ the number of questions, and $A_b(P)$ the infimum of $\mathbb E_P T$ over all correct trees of worst-case depth at most $b$. All logarithms below have base two. Let $C_j=\lfloor2^j/3\rfloor$, $h=\lceil\log_2(3K)\rceil$ and $s=C_h-K$. The sparse depth optimum is $h$.

**Candidate theorem.** For $h\ge4$, put $r(v)=\min\{j\ge2:j\equiv h\bmod 2,\ C_j\ge v+s\}$. If the winner is uniform conditional on $V$, then

$$
 A_h(P)\ \ge\ h-\mathbb E_P r(V)+5/3.
$$

For arbitrary priors on this support the following bounds also hold.

$$
 H_P(V)-3 \ \le\ A_{h+1}(P)\ \le\ H_P(V)+8.
$$

In particular take $K=C_h$, choose $P(V=v)$ proportional to $1/v^2$, and permute and globally flip signs uniformly. Then $A_h(P)=h-O(1)$ while $A_{h+1}(P)=O(1)$. The same distribution has positive probability on every feasible input. Only the upper bound on worst-case depth changes. This is a family of examples, with no claim that every prior benefits.

## 2. Lower bound at the exact budget

At a remaining depth $d$ and a surviving complete sparse problem of radius $L>2^{d-2}$, follow the first two answers consistent with zero. The two-answer lemma preserves every input of the smaller problem of radius $L-2^{d-2}$.

Here is the argument in brief. On one signed center ray at $m$ consecutive positive levels, use the two neighboring challenger magnitudes, omitting the infeasible top neighbor. For one fixed challenger this gives at least $2m-1$ worlds. Each correct threshold leaf contains at most two of them, since its box would otherwise include an intervening opposite winner. With both challengers possible, depth $q\ge1$ thus requires $m\le2^{q-1}$. A center test divides the levels, so induction applies to both intervals. A challenger test leaves the other family intact on its zero side. At $q=1$ any two levels include all three labels. This works for signed and magnitude tests since both restrict a fixed ray to intervals.

Deleting a central integer on the first zero answer would leave a tail of more than $2^{d-2}$ center levels with both challenger choices on the other side. Repeating that axis on the next query leaves the other two axes unrestricted, exceeding the one-challenger leaf budget. Deleting a central integer on a different axis on the second zero answer also violates that leaf budget, with the first axis set to zero. These facts prove the preservation claim.

Since $C_d-2^{d-2}=C_{d-2}$, after $h-r(v)$ such answers the entire level $v$ survives with a common transcript. Each earlier application is legal since the retained radius is at least $v\ge1$. The zero vector itself need never be admissible. Three equiprobable winners still require at least $5/3$ questions on average, by the lengths of three binary prefix codewords. Average over $v$ to get the first bound. When $s=0$, $r(v)\le\log_2(3v)+2$, whose expectation is bounded for the specified power law.

A separate lower bound holds at any budget. At a correct leaf, fix the winner sign and which of the two other axes plays challenger. Two surviving levels $v,w$ with $w\ge v+2$ would place the intervening opposite winner with magnitudes $(v,v+1,0)$ on those rays in that same box. Thus at most two levels survive per orientation. The winning axis is fixed at the leaf, giving at most eight possible values of $V$ in total. Since the transcript is prefix-free, $\mathbb E T\ge H(\text{transcript})\ge H(V)-3$.

## 3. An ordered tree with one spare query

Let $a,b,c$ be the three magnitudes. Test $a\ge1$. If false compare $b$ with $c$, using $b$ as pivot. Otherwise test $b\ge1$ and compare $a$ to $b$ if true, or to $c$ if false. The sparse promise makes these comparisons sufficient. Denote the route by $R$.

Group possible pivot values into adjacent pairs starting at 0 on the first route and 1 otherwise. Let $J$ be the pair index starting at zero. Once it is known, one threshold on the rival at the second value of the pair identifies the winner. A threshold beyond $K$ may be omitted. This uses at most three questions outside the search for $J$.

Write $M=2^{h-2}$ and use $N=\lfloor K/2\rfloor+1$ ordered symbols, padding with a dummy if needed. We have $N\le3M/4$ from $K\le\lfloor4M/3\rfloor$ (check $M=4,8$ directly). For each route choose any mass vector $q$ on these symbols, using the uniform law if a training route is empty. Assign index $i$ to the ordered slot

$$
 z_i=i+\left\lfloor (M-N)\left(\sum_{j<i}q_j+q_i/2\right)\right\rfloor.
$$

Slots strictly increase and lie in $[0,M-1]$. Traverse the complete binary tree of slots, skipping nodes with one occupied child. Every nontrivial split is a threshold on $J$, hence a single threshold on the pivot. Search costs at most $h-2$ and the full tree costs at most $h+1$, including zero-frequency inputs.

Each neighbor of $z_i$ is at distance at least $(M-N)q_i/2\ge Mq_i/8$ by the added unit spacing. A dyadic block of width at most this distance containing $z_i$ isolates it. Thus for $q_i>0$ the search costs at most $\lceil\log_2(8/q_i)\rceil$. Taking $q=P(J\mid R)$ gives expected cost at most $7+H(J\mid R)\le8+H(V)$ since the pivot is $V$ or $V-1$. For positive estimated weights the bound acquires the expected conditional KL divergence in bits. The pilot uses raw empirical counts. Zero training counts preserve the hard cap, while the KL bound can then be vacuous.

For the power-law family a preset $q_i$ proportional to $1/[(i+1)(i+2)]$ already gives bounded mean since $\mathbb E\log(V+1)$ is bounded. The asymptotic separation itself requires no learning. A learned prior can help when the location of frequent inputs is unknown.

## 4. Pilot

For each $h\in\{8,12,16\}$ take $K=C_h$. Sample a level with mass proportional to $(1+|v-m|)^{-2}$, with $m=1$ for the small regime or $m=(K+1)/2$ for the middle regime. The flat control is uniform over levels. For all three, randomize permutations and global sign uniformly. There are $12K-6$ distinct signed inputs. Global sign does not change these policies, and duplicate loser orders at level one are weighted equally. The code enumerates all levels and all six permutations, checks the selected winner, and sums weighted measurement counts using floating-point arithmetic.

The baseline implements the manuscript's sparse tree at cap $h$. It minimizes worst-case depth. Its mean need not be optimal at that cap. The four other policies share the same routing and slot construction at cap $h+1$. Balanced uses uniform slot weights. Preset uses the decreasing law above. Known uses the true conditional weights. Fitted uses 1,024 training events per trial, sampled directly as multinomial counts of sufficient statistics $(R,J)$. Test expectations integrate the full population. The reported SD is across 30 independently drawn training sets within a condition. The seed is reset for each condition. Known weights are a reference, with no guarantee of minimizing the finite-sample mean under integer slot rounding.

| $h$ | Level law | Lower at $h$ | Baseline | Balanced | Preset | Known | Fitted ± SD |
|---:|---|---:|---:|---:|---:|---:|---:|
| 8 | Small | 6.641 | 7.745 | 8.376 | 5.751 | 5.151 | 5.154 ± 0.005 |
| 8 | Middle | 1.689 | 8.000 | 8.465 | 8.655 | 6.315 | 6.345 ± 0.055 |
| 8 | Flat | 2.302 | 7.992 | 8.178 | 8.361 | 8.178 | 8.177 ± 0.001 |
| 12 | Small | 10.592 | 11.747 | 12.374 | 6.018 | 5.504 | 5.508 ± 0.005 |
| 12 | Middle | 1.668 | 12.000 | 12.459 | 12.667 | 7.066 | 7.130 ± 0.042 |
| 12 | Flat | 2.330 | 12.000 | 12.167 | 12.567 | 12.167 | 12.188 ± 0.002 |
| 16 | Small | 14.587 | 15.747 | 16.374 | 6.078 | 5.601 | 5.615 ± 0.008 |
| 16 | Middle | 1.667 | 16.000 | 16.459 | 16.667 | 7.251 | 7.346 ± 0.053 |
| 16 | Flat | 2.333 | 16.000 | 16.167 | 16.639 | 16.167 | 16.394 ± 0.002 |

At $h=16$ the small-law fitted mean is 61.51% below the proved cap-16 lower bound. This is an empirical mean over fitted trees compared to a mathematical lower bound. The middle-law lower bound is too weak for such a conclusion. The fitted strategy there saves 55.92% relative to the preset at the same cap. The flat-law fitted strategy costs 2.46% more than the original baseline. All fitted policies attained a peak of $h+1$.

Independent checks enumerate every nontrivial signed and magnitude threshold on the $K=5$ support. In the objective restricted to the six unit inputs, with correctness still required on all 54 worlds, the exact total is 22 at cap four and 16 at cap five. A separate recursive traversal checks the slot depth computation on 66 trees.

## 5. What would make this a stronger ICML submission?

1. Test the lower and upper proofs against exhaustive small instances with additional support geometries, including nonzero third coordinates. The argument for the entropy upper bound uses sparsity. Any extension should state exactly what replaces it.
2. Compare the code construction against optimal height-limited alphabetic trees for small problems and optimal unrestricted feature trees where feasible. Add a fitted location and spread baseline. The gain over a preset decreasing prior may come entirely from estimating the center.
3. Fit on multiple modes and evaluate on shifted modes, heavier tails and mixtures. Measure worst-case cost, mean and upper quantiles, plus regret to the best policy in a fixed class. A simple safe candidate is to choose between the original tree, a preset, and several fitted trees using an independent validation set. With $L$ fixed candidates and $n$ independent validation samples, Hoeffding and a union bound imply excess mean at most $2(h+1)\sqrt{\log(2L/\delta)/(2n)}$ with probability $1-\delta$ using natural log here. This guarantee is distribution specific. The depth guarantee holds under arbitrary shift within the promise.
4. Select one external task whose sensor interface actually returns a threshold bit. Use training-only priors and a test set split by device or time. Report how often the sparse promise fails and charge for detecting failures. A full-value read or a freely observed aggregate changes the model.

### Priority checks

[Cicalese, Laber and Saettler, ICML 2014](https://proceedings.mlr.press/v32/cicalese14.html) already study simultaneous approximation of expected and worst testing cost. [Height-limited alphabetic binary trees](https://doi.org/10.1137/S0097539792231167) and [entropy-sensitive simple queries](https://arxiv.org/abs/1611.01655) are established topics. The candidate contribution is the forced common prefix and an additive-one transition for a constrained winner-identification task. A tight budget also forces a complete tree in ordinary balanced search. Establishing a genuinely broader principle beyond that analogy is the main novelty risk.

### Reproduction

Extract the companion archive and run the following from its root with Python 3.12.16. The checks use Python assertions, so leave optimization disabled.

~~~bash
python -m pip install numpy==2.3.5
OPENBLAS_NUM_THREADS=1 python pilot.py
python verify.py
~~~

The scripts use no network access during evaluation. The CSV files contain all nine summaries and 270 trial records. These are synthetic costs measured in threshold queries. They do not measure trading returns, LLM behavior, or a deployment.
