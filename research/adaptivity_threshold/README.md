# When Does Adaptivity Matter?

### A Sharp Threshold for Identifying Dominant Factors under Partial Observability

[Eight-page manuscript](paper/main.pdf) · [Overleaf source](Overleaf.zip?raw=1) · [Study plan](PLAN.md) · [Queries](policies.py) · [Reproduce](#reproduce)

Three signed contributions nearly cancel. A measurement returns one bit about one coordinate. When does the right to choose the next threshold after seeing previous answers save more than a constant factor?

![For three factors, the fixed cost changes from 3 to 200 at one margin. At that boundary optimal adaptive depth is between 8 and 10.](phase.png)

## Main result

Assume a nonempty domain of signed coordinates bounded in magnitude by $B$. The absolute sum is at most $\epsilon$. The largest magnitude leads the runner-up by at least $\gamma>0$. Each query tests $x_i\ge t$ or $|x_i|\ge t$. Let $K=\lfloor B/\gamma\rfloor$. Count worst-case queries with exact answers. Direct pairwise comparisons, arbitrary Boolean encodings and full numerical reads are outside this model.

| Three factors | Optimal fixed count | Adaptive depth |
|---|---:|---:|
| $\epsilon<\gamma$ and $B+\epsilon<3\gamma$ | 2 | 2 |
| $\epsilon<\gamma$ and $B+\epsilon\ge 3\gamma$ | 3 | 3 |
| $\gamma\le\epsilon<2\gamma$ | $2K$ | Between $\lceil\log_2(2K+1)\rceil$ and $\max(6,3+\lceil\log_2 K\rceil)$ |
| $\epsilon\ge 2\gamma$ | $2K$ | Between $\lceil\log_2(2K+1)\rceil$ and $2\lceil\log_2(K+1)\rceil+1$ |

At $B=100$ and $\epsilon=\gamma=1$, the general upper bound is 15. Screening for magnitudes of at least one and comparing adjacent pairs of bins improves it to **10**. The minimum lies between **8 and 10**. The exact fixed optimum is **200**. Exhaustion over 89,106 unique-winner triples and over all 90,901 integer triples with ties allowed gives zero errors. These sets overlap. The all-zero case returns the first index. Grid ties are a separate extension.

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

The adaptive policy asks if the magnitude of the second entry reaches 60 after localizing the first to bins 59 and 60. Both coordinates have the same signs across the two worlds, but the final bit reverses the decision. If no valid gap is available on an integer task, use `refine(oracle, n, B)` and allow any tied winner. Real positions may be represented in integer ticks. The integer implementation uses positive integer bounds and margins.

## What the evidence supports

* **Exact optimization.** The [independent solver](exact.py) uses hitting sets and depth feasibility, without analytic lower bounds. Of [76 integer domains](results/optima.csv), 18 are empty. [All 58 feasible ones](results/checks.csv) satisfy the inequalities. All 42 three-factor fixed counts and all 12 low-radius triple depths agree with the exact formulas. The [large-grid audit](results/boundary.csv) checks the improved policy separately. The generic depth in [scaling.csv](results/scaling.csv) refers to the general binary strategy, with the near-boundary refinement tabulated in boundary.csv.
* **Source errors.** Theorem 5 gives fixed and adaptive raw-read rates for independent binary noise. At $K=256$ and 5% flips, the short tree walk solves 400/400 hard swaps with fresh errors, 283/400 with copied answers. It consumes 193.6 and 205.4 raw answers on average. [All six policies](results/noise.csv) have unequal budgets. Sampled 100% accuracy does not certify zero error.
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

Use Python 3.12.16 from this directory. The solver and simulations use the CPU. No model key, paid call, or new financial data download is needed. The script regenerates the tables before checking their hashes, so use a clean checkout to preserve local edits.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
sh reproduce.sh
```

The numerical environment is pinned in [requirements.txt](requirements.txt). [exact.py](exact.py) writes finite optima, [study.py](study.py) runs checks, scaling, replays and noise, [boundary.py](boundary.py) exhausts the large triples and [figures.py](figures.py) draws the figures. [checks.py](checks.py) has 13 tests. Seven table digests are in [SHA256SUMS](SHA256SUMS). Results regenerate independently of the manuscript typesetting.

To rebuild the PDF, run `cd paper && tectonic main.tex`. The ZIP has main.tex at its root. The draft uses the repository's ICML 2026 style and is anonymous. Check the target year's instructions and anonymize supporting files before submission. No submission has been made.

## Relation to earlier experiments and audit trail

The earlier [multi-factor proof](../../docs/experiments/multi-driver-queries/THEORY.md) treats an integer grid, possible ties and an optional visible competitor. The [Think / Ask appendix](../think_ask/v2/paper/main.tex) develops graph bounds and a continuum margin variant. This study focuses on the centered support with a promised gap, including the exact low-radius transition, paired bins, the dimension contrast, bounded rounds and fresh versus persistent errors. Existing distributed argmax and noisy-search methods are cited in the paper. Priority has not been established by a comprehensive literature review.

The [plan](PLAN.md) followed prior inspection of the underlying datasets. The second small-radius cutoff, the paired-bin upper bound, grid tie extension and the specific screen, solver limits and channel settings were developed during implementation. The experimental checks are descriptive. No production strategy, unrelated experiment or trading recommendation is changed.
