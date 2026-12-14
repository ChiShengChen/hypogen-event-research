# When Does Adaptivity Matter?

### A Sharp Threshold for Identifying Dominant Factors under Partial Observability

[Manuscript and appendix](paper/main.pdf) · [Overleaf source](Overleaf.zip?raw=1) · [Study plan](PLAN.md) · [Queries](policies.py) · [Reproduce](#reproduce)

Three signed contributions nearly cancel. A measurement returns one bit about one coordinate. When does the right to choose the next threshold after seeing previous answers save more than a constant factor?

![For three factors, the fixed cost changes from 3 to 200 at one margin. At that boundary the optimal adaptive depth is 9. Shaded intervals on the right have a one-bit gap.](phase.png)

## Main result

Assume a nonempty domain of signed coordinates bounded in magnitude by $B$. The absolute sum is at most $\epsilon$. The largest magnitude leads the runner-up by at least $\gamma>0$. Each query tests $x_i\ge t$ or $|x_i|\ge t$. Let $K=\lfloor B/\gamma\rfloor$. Count worst-case queries with exact answers. Direct pairwise comparisons, arbitrary Boolean encodings and full numerical reads are outside this model.

Let $h=\lceil\log_2(3K)\rceil$. The first two rows assume a nonempty domain. The last row uses a separate public promise and can overlap the preceding rows.

| Three factors | Optimal fixed count | Optimal adaptive depth |
|---|---:|---:|
| $\epsilon<\gamma$ and $B+\epsilon<3\gamma$ | 2 | 2 |
| $\epsilon<\gamma$ and $B+\epsilon\ge 3\gamma$ | 3 | 3 |
| $\gamma\le\epsilon<2\gamma$ | $2K$ | $h$ or $h+1$ |
| $\epsilon\ge 2\gamma$ | $2K$ | From $h$ to $2\lceil\log_2(K+1)\rceil+1$ |
| $\epsilon\ge\gamma$ and some magnitude is promised below $\gamma$ | $2K$ | Exactly $h$ |

**At $B=100$ and $\epsilon=\gamma=1$, the optimum is 200 fixed queries or 9 adaptive queries.** This is a 95.5% reduction in the worst case. Both optima apply to real inputs with the promised gap. They also hold on the unit integer grid allowing ties and accepting any maximizer.

### When the third live coordinate costs one bit

The sparse lower bound $h$ is sometimes unattainable without the extra promise. For $\gamma\le\epsilon<2\gamma$,

$$
K=(4^m-1)/3,\qquad m\ge3 \quad\Longrightarrow\quad D=2m+1=h+1.
$$

| Resolution | Sparse optimum | General optimum | Extra cost |
|---:|---:|---:|---:|
| 20 | 6 | 6 | 0 |
| 21 | 6 | 7 | 1 |
| 85 | 8 | 9 | 1 |
| 100 | 9 | 9 | 0 |
| 341 | 10 | 11 | 1 |

**Finite obstruction.** At $K=21$ there are 3,786 signed integer triples with unit gap and radius. The [proof](results/k21.proof) contains 10,054 rows. At each state one pivot per feature certifies two overlapping hard restrictions, collectively covering every real cut on that feature. An [independent checker](verify_obstruction.py) verifies all 51,798 terminal states without running the search. This rules out six queries even when signed and magnitude thresholds are both allowed.

**Lifting to infinitely many scales.** The [two-answer argument](paper/depth.tex) preserves a smaller general problem. If eight reads worked at 85, the two answers consistent with zero would leave a six-read solution at $85-64=21$. Iteration gives the infinite family. The obstruction transfers to real coordinates by scaling the integer inputs by the margin.

**Larger upper bound.** The [geometric recursion](paper/geometry.tex) uses the aggregate bound to distinguish the two rivals of a large candidate in two questions after localizing its bin pair. Four [finite base trees](results/base_trees.json) are checked on unclipped bin ranges. Together these give exactly nine reads throughout **85–127**, also at 128 when $\epsilon=\gamma$. At equality all depths for $1\le K\le33$ are determined. The [range table](results/windows.csv) distinguishes the previous construction, the new sufficient caps and the necessary cap. At 129 the interval is still 9–10.

### Worst case versus average cost

Both trees made zero errors on these exhaustive grids. The second row includes the first. Means give every admissible integer triple equal weight.

| [Grid audit](results/boundary.csv) | Worlds | Screen max | Screen mean | Recursive max | Recursive mean |
|---|---:|---:|---:|---:|---:|
| Unique winner, unit gap and radius | 89,106 | 10 | 6.049 | **9** | 7.870 |
| Ties allowed, unit grid and radius | 90,901 | 10 | 6.073 | **9** | 7.880 |
| Unique winner, bound 201, gap 2, radius 3 | 827,508 | 10 | 6.064 | **9** | 7.873 |

The dispatcher retains the [analytic tree](paper/tree.tex) whenever it meets the improved budget and uses the geometric tree otherwise. Use `identify` for this policy, `near_boundary` for the original screen, and `sparse` only with the extra public promise. The screen has a smaller mean on the 100-unit grid. Neither method claims mean optimality.

Four factors suffice to hide the winner even at exact cancellation. Swapping the first two entries in $(2t,2t-2,1-2t,1-2t)\gamma$ reverses the winner while preserving sum zero. For fixed dimension at least four, the fixed cost is linear in $K$ and the adaptive depth logarithmic. In the difficult regimes, the optimal total cost with $R$ batches has order $K^{1/R}$ for fixed $R$ and dimension. In the 100-unit example, two batches take between 18 and 60 questions, three need at most 36.

### Try a pair of indistinguishable signs

Run in this directory. The public parameters are promises. Only the oracle reads the vector.

```python
from policies import Oracle, identify

for vector in ((60, -59, 0), (59, -60, 0)):
    for adaptive in (False, True):
        oracle = Oracle(vector)
        winner = identify(oracle, n=3, B=100, gap=1, eps=1, adaptive=adaptive)
        print(vector, adaptive, winner, len(oracle.log), oracle.log[-1])
```

The recursive tree first checks the first magnitude at 29, the second at 50 and the third at 1. Both inputs give the same three answers. A binary search then groups the second magnitude into an adjacent pair. The two inputs fall on opposite sides of the cut at 60. The final test of the first magnitude is at 59 or 61, respectively. If no valid gap is available on an integer task, use `refine(oracle, n, B)` and allow any tied winner. Real positions may be represented in integer ticks. The integer implementation uses positive integer bounds and margins.

## What the evidence supports

* **Exact optimization.** The [independent solver](exact.py) uses hitting sets and depth feasibility, without analytic lower bounds. Of [76 integer domains](results/optima.csv), 18 are empty. [All 58 feasible ones](results/checks.csv) satisfy the inequalities. All 42 three-factor fixed counts and all 12 low-radius triple depths agree with the exact formulas. [Scaling](results/scaling.csv) includes the new bounds. The [path audit](results/certificates.csv) expands bin intervals symbolically. At $K=100$ the general tree has 302 paths certified by interval dominance, 18 by the singleton sign rule and 6 impossible unanimous-sign paths. This check uses the sign lemma and verifies implementation logic independently of grid sampling.
* **Source errors.** Theorem 6 gives fixed and adaptive raw-read rates for independent binary noise. At $K=256$ and 5% flips, the short tree walk solves 400/400 hard swaps with fresh errors, 283/400 with copied answers. It consumes 193.6 and 205.4 raw answers on average. [All six policies](results/noise.csv) have unequal budgets. Sampled 100% accuracy does not certify zero error.
* **Unknown margin.** The three sign tests alone get 59/113 disclosure rows right. Screening with a sufficient certificate then falling back to exact refinement exits early 14 times, yet raises mean cost from 14.47 to 16.14. A similar reversal appears in the image contrasts. The aggregate bound is simulated and free, which favors screening.

![Empirical accuracy on swap witnesses when repeat errors are independent or persist.](noise.png)

| [Replay](results/tasks.csv) | Observations | Binary | Refine | Screen + refine |
|---|---:|---:|---:|---:|
| Price, volume, currency | 113 | 20.17 | 14.47 | 16.14 |
| Four disclosure factors | 48 | 20.19 | 18.54 | — |
| Three image contrasts | 1,797 | 14.43 | 8.48 | 10.87 |
| Four image contrasts | 1,797 | 21.17 | 11.61 | — |

Numbers are mean binary reads. The three columns return correct winners on every applicable row. [Row-level results](results/replay.csv) record vectors, target margins for evaluation, zero-based choices, costs and early exits. Disclosure rows reuse the [three-factor archive](../../benchmarks/evidence_transfer.csv) and [four-factor archive](../../benchmarks/noisy_disclosure.csv). Both image tasks reuse the same [Digits](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html) images. Targets are derived contrasts. No classifier, autonomous LLM or market forecast was evaluated.

## Reproduce

For the computer-assisted parts alone, run these commands here or inside the supplementary directory in the Overleaf ZIP. Both checks use only the Python standard library and work with assertions disabled.

```bash
python -O verify_obstruction.py
python -O verify_bases.py
```

The verifier [for the four upper bounds](verify_bases.py) checks 287, 935, 844 and 4,697 possible bin triples for caps 5, 9, 10 and 20 respectively. These are abstract bins, distinct from the signed integer worlds used for the lower bound. To reconstruct the proof and the trees themselves use [obstruction.py](obstruction.py) and [base_trees.py](base_trees.py), or run the full study below.

Use Python 3.12.16 from this directory. The solver and simulations use the CPU. No model key, paid call, or new financial data download is needed. The script regenerates the tables before checking their hashes, so use a clean checkout to preserve local edits.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
sh reproduce.sh
```

The numerical environment is pinned in [requirements.txt](requirements.txt). [exact.py](exact.py) writes finite optima, [study.py](study.py) runs checks, scaling, replays and noise, [boundary.py](boundary.py) exhausts the large triples, [certificates.py](certificates.py) checks abstract answer paths and depth intervals, and [figures.py](figures.py) draws the figures. [checks.py](checks.py) has 19 tests, including rejection of corrupted certificates. Digests for nine tables and the two proof artifacts are in [SHA256SUMS](SHA256SUMS). Results regenerate independently of the manuscript typesetting.

To rebuild the PDF, run `cd paper && tectonic main.tex`. The ZIP has main.tex at its root. The main text ends on page eight. The PDF has eleven pages including references and appendices. The draft uses the repository's ICML 2026 style and is anonymous. Check the target year's instructions and anonymize supporting files before submission. No submission has been made.

## Relation to earlier experiments and audit trail

The earlier [multi-factor proof](../../docs/experiments/multi-driver-queries/THEORY.md) treats an integer grid, possible ties and an optional visible competitor. The [Think / Ask appendix](../think_ask/v2/paper/main.tex) develops graph bounds and a continuum margin variant. This study focuses on the centered support with a promised gap, including the exact low-radius transition, paired bins, the dimension contrast, bounded rounds and fresh versus persistent errors. Related work includes [interactive scalar quantization](https://arxiv.org/abs/1505.04202), [extremum computation with independent nodes](https://faculty.coe.drexel.edu/jwalsh/Torabi_DCC_2016.pdf) and [MurTree](https://jmlr.org/papers/v23/20-520.html). The claim here concerns the signed aggregate support, zero-error worst-case depth and propagation of a finite obstruction. This targeted comparison does not establish priority.

The [plan](PLAN.md) followed prior inspection of the underlying datasets. The second small-radius cutoff, the paired-bin upper bound, grid tie extension and the specific screen, solver limits and channel settings were developed during implementation. The sparse lower bound, exact sparse policy, recursive tree, and interval checks were added after the initial 8–10 bound in [PR #103](https://github.com/ChiShengChen/hypogen-event-research/pull/103). The experimental checks are descriptive. No production strategy, unrelated experiment or trading recommendation is changed.
