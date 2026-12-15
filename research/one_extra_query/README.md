# One extra query for zero-error identification

[Read the eight-page paper](extension/paper/main.pdf) · [TeX source bundle](extension/paper/One_Extra_Query_Overleaf.zip) · [Browse the results](extension/results) · [Original pilot](One_Extra_Query.md)

**Research draft · 15 December 2026.** How much does an exact worst-case deadline cost on average? At one resolution, every correct tree with a budget of 16 must use **at least 14.587** queries in expectation. With a budget of 17, a weighted tree uses **6.151**. These statements concern the same input distribution. Only the permitted maximum changes. The first number is a lower bound rounded to three decimals. The second is a feasible cost, with no claim of mean optimality.

![Exact-budget lower bound, weighted construction with one more query and effect of slack](extension/paper/frontier.png)

## What is established in the draft

An unknown signed vector has $n\ge3$ coordinates of magnitude at most $B$. The largest magnitude is separated from the runner-up by at least $\gamma>0$. At most two magnitudes reach $\gamma$, and the absolute value of the signed sum is at most $\epsilon\ge\gamma$. Each query compares one signed coordinate or its magnitude to a real threshold. A deterministic tree must name the largest magnitude correctly even on zero-probability inputs.

* For $K=\lfloor B/\gamma\rfloor\ge1$ and $c=2^{n-1}-1$, the minimum worst-case depth is $h=\lceil\log_2(cK)\rceil$. The proof extends the sparse three-coordinate argument in the [companion study](../adaptivity_threshold/) and [PR 109](https://github.com/ChiShengChen/hypogen-event-research/pull/109).
* On the unit integer model, let $V$ be the winning magnitude with probabilities $p_v$. At depth $b\ge h+1$, the optimum mean lies between $H(V)-1$ and $H(V)+3+\log_2(3c+1)$ for every prior. At every feasible budget and for decreasing level probabilities it equals $b-\mathbb E\log_2(1+(2^b-cK)p_V)$ up to an additive constant depending only on $n$.
* At $K=\lfloor 2^h/c\rfloor$ and fixed dimension, use $p_v\propto v^{-2}$ with uniform permutations and signs. At the tight cap the optimal mean is $h-O_n(1)$. One additional allowed query suffices for bounded mean. The separation does not require learning. The upper bound for a fitted prior includes terms for distribution shift and finite samples.
* A continuous construction preserves the entire optimum curve on a union of open boxes with all coordinates nonzero. This construction still has at most two positive magnitude bins. The larger real domain with $\gamma\le\epsilon<2\gamma$ also exhibits the separation.
* A universal pointwise lower bound suggested by a leaf count **fails**. At $K=5$, $h=4$, the input $(-5,0,4)$ can terminate in two tests in a correct depth-four tree. Appendix A and [the regression test](extension/tests.py) give the witness. The lower bound uses a forced common prefix and conditional entropy.

The arguments are provided as proof drafts. Exact search checks finite instances. No independent formal verification or literature priority certification is claimed.

## Evidence and controls

| Question | Result | Data |
|---|---|---|
| Does exhaustive minimax search match the formula? | All 23 instances, $n=3$ through $7$ | [Search](extension/results/minimax.csv) |
| Is the weighted construction optimal in mean? | The largest gap to the optimum across 45 small cases is 2 queries | [Exact expected costs](extension/results/expected.csv) |
| Do the continuous boxes preserve the gap? | 516 boxes, 141,588 exact rational grid points | [Continuous lift](extension/results/lift.csv) |
| What happens between saturated resolutions? | 96 budget settings, plus a separate sweep to dimension 16 | [Budgets](extension/results/budgets.csv) · [Dimensions](extension/results/dimensions.csv) · [Frontier](extension/results/frontier.csv) |
| Does a better ordered code help? | At $K=1365$ on Small, the pilot costs 5.504 and the optimal ordered search costs 5.472 with the same routing and known law | [20 controls](extension/results/ordered.csv) |
| Does validation selection transfer? | Matched Small reduces 11.747 to 5.510. Small to Middle raises 12.000 to 12.666 | [Means](extension/results/shift.csv) · [120 fits × 4 targets](extension/results/trials.csv) |
| Does more training help the add-one policy? | At $K=85$ on Small, increasing sample size from 16 to 4,096 reduces 7.760 to 5.766 | [Means](extension/results/learning_curve.csv) · [600 fits × 4 targets](extension/results/learning_trials.csv) |

The [pilot archive](One_Extra_Query.zip) preserves the earlier three-coordinate experiment, including 270 fits. Its 5.615 mean at cap 17 uses an empirical ordered code on routes and pivot pairs. The 6.151 above uses a preset weighted level map applicable in every dimension. The two numbers describe different methods.

## Replay outside the sparse model

Only 7 of the 3,755 archived row appearances satisfy the unit integer promise. We separately evaluate a [policy for arbitrary bounded integer vectors](extension/guarded.py). The safe continuation budget $U$ is sufficient and can exceed the minimum. A validation set chooses among the analytic fallback, a fitted tree at budget $U$, and a fitted tree at budget $U+1$.

![Source and target distribution shifts with costs on unrestricted held-out tasks](extension/paper/heldout.png)

| Test task | Rows | Archived refine | Fitted at U | Fitted at U+1 | Selected mean | Peak / cap |
|---|---:|---:|---:|---:|---:|---:|
| Price, volume, currency | 18 | 15.167 | 12.889 | 10.111 | 10.111 | 21 / 22 |
| Price, volume, mix, currency | 8 | 22.500 | 12.500 | 7.125 | 7.125 | 15 / 23 |
| Three image contrasts | 360 | 8.264 | 6.486 | 6.494 | 6.494 | 17 / 18 |
| Four image contrasts | 360 | 11.192 | 7.728 | 7.736 | 7.728 | 23 / 25 |

All three guarded policies returned a maximum for each held-out row. The additional allowance slightly raised mean cost in both image tasks. Both use the same source images. Disclosure test sets are small and can share issuers. The replay is exploratory and measures only binary acquisition costs. It does not evaluate forecasts or image classifiers.

[Per-row costs](extension/results/replay_costs.csv) · [Splits and policy choices](extension/results/replay_summary.csv)

## Reproduce

From the repository root with Python 3.12, install the two packages in the environment of your choice. The numerical run requires only a CPU and the files in this checkout.

~~~sh
python -m pip install -r research/one_extra_query/extension/requirements.txt
sh research/one_extra_query/extension/reproduce.sh
~~~

The script regenerates the 13 CSV files and four figure files, runs 13 tests and checks [SHA256SUMS](extension/SHA256SUMS). The reference run used CPython 3.12.16, NumPy 2.3.5 and Matplotlib 3.10.8 with one BLAS thread. A clean rerun matched all 17 files. Exact figure hashes can depend on the font and rendering environment. Assertions must remain enabled. To check the committed outputs without rerunning the experiments, run the following from the root.

~~~sh
cd research/one_extra_query/extension
python tests.py
sha256sum -c SHA256SUMS
~~~

The experiment imports the original [pilot](pilot.py) for the route control. The replay verifies the byte hashes of [the fixed input vectors](../adaptivity_threshold/results/replay.csv), [the three-factor archive](../../benchmarks/evidence_transfer.csv) and [the four-factor archive](../../benchmarks/noisy_disclosure.csv). The replay splits disclosures by year, using 2024 for validation and 2025 for evaluation. The Digits split uses the first 1,078 rows to fit, the next 359 to validate and the last 360 to test.

For the manuscript, compile [main.tex](extension/paper/main.tex) in its directory with Tectonic or use the source bundle. The archived PDF and the independent Tectonic build from the unpacked bundle have matching text and page renders. The 2026 style is used for a research draft.

## Scope and next checks

The problem studied here is exact one-bit acquisition with known public constraints. The model leaves out noisy observations, heterogeneous costs and unknown sparsity. The main open questions are a tight profile for arbitrary nonmonotone priors at the minimum budget and the true optimum for general dense inputs. An independent, prespecified replay would be needed for a stronger empirical claim.
