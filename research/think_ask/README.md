# When to Think and When to Ask

[Paper PDF](paper/main.pdf) · [Overleaf ZIP](Overleaf.zip) · [Pre-outcome plan](https://github.com/ChiShengChen/hypogen-event-research/blob/b76631bd4f9df06aa5787e635beaeeb1bf6f65e0/research/think_ask/PLAN.md) · [Novelty matrix](LITERATURE.md) · [Sources and inherited claims](sources.md)

**The primary hypothesis failed.** Think buys deeper query planning. Ask buys a noisy observation. Stop predicts the largest magnitude. Abstain takes 0.60. At 0.04 per observation and 0.01 per additional planning step, a confidence gate spent almost every time and lost to myopic Bayesian value of information.

| Test | Proposed | Best non-oracle | Relative change |
|---|---:|---:|---:|
| Locked 5,000 worlds | 0.668584 | 0.679696 myopic | −1.63% |
| Derived Iris 75 | 0.617200 | 0.627200 myopic | −1.59% |
| Derived Wine 90 | 0.632222 | 0.632222 full | 0.00% |
| Quaker clipped 9 | 0.696667 | 0.831111 information gain | −16.18% |

Paired primary difference −0.011112, 95% bootstrap interval [−0.013430, −0.008792]. All five seed contrasts are negative. A row is the cluster including all potential method responses. Resampling is stratified by simulation seed. This is significant in the adverse direction under the synthetic design. [All controls and seed differences](paired.csv) · [All net scores, hits, coverage, costs](scores.csv) · [External row intervals](external.csv) · [Raw paths](paths.csv.gz). Secondary comparisons are descriptive. No issuer population intervals from one or two companies.

![Exact reward for reoptimizing the first question](paper/gain.png)

**Post hoc explanation.** The population gross value of deeper planning is 0.00063649, below the assumed 0.01 price. Only centers ±7 pay for themselves. There the myopic and deep thresholds are 3 and 4, with a gross difference of 0.010875. A perfect free routing lookup with paid planning gains only 0.00005121 overall. Realized gain can be negative even without the price due to sampling. [Exact conditional values](centers.csv) · [20 noise/price pairs](stress.csv). The confidence-only column uses exact raw hit probabilities grouped as fractions. An initial development check using max(hit, abstention) discarded information. We corrected that diagnostic to avoid falsely claiming an intrinsic limitation of all confidence policies. Neither diagnostic changed the primary gate because 0.60 is below 0.80.

**Revised hypothesis, unconfirmed.** Estimate the advantage of changing the first measurement conditional on its cost and the geometry of the feasible set. Predict this advantage on unseen matrices before solving the deeper tree. Charge predictor cost and compare to a flexible confidence lookup, one-step VOI and full lookahead. At 10% error, query price 0.08 produced a larger available gain than 0.04 in this exploratory sweep. Selecting only that price would overstate the evidence.

## Actual model calls

| Decoder | No bit | Strict magnitude | Selected | Routed |
|---|---:|---:|---:|---:|
| gpt-6.2-astra | 6/12 | 10/12 | 6/12 | 9/12 |
| gpt-6.1-terra | 4/12 | 8/12 | 5/12 | 8/12 |
| Fixed posterior formula | 9/12 | 11/12 | 10/12 | 10/12 |

[Per-row inputs and choices](transfer.csv) · [Usage and hashes](usage.csv) · [Grid damage](preprocessing.csv). Separate first pilot on the nine Quaker rows in original integer units, first/repeat/third/majority/weak bit: Astra 6/7/6/6/8 hits, Terra 6/7/7/7/7. The weak question uses greater than or equal. The follow-up compares strict magnitude, optimized threshold and #96 routing on both firms with volume visible and price queried. Different units, bounds and prompts. Shared cases cannot be counted twice. These are experimental calls with externally supplied facts. No autonomous LM policy, retrieval or trading result is established.

Each JSON archives model identifier, exact request, schema, parsed output, CLI version and resource receipt. Eight initialization failures in init_failure returned no picks (read-only app-server state). Retried in a writable temporary CLI home using the same ChatGPT login, with no paid API. Dollar cost unavailable. Token counts include shared context. The service exposes model aliases, not immutable weight hashes. Numerical repeat/plurality are Monte Carlo controls, separate from LM votes. Sticky simulations copy the first answer for an identical repeated threshold, with a deliberately misspecified iid decoder.

## Reproduce offline

Python 3.12, numpy 2.3.5, scipy 1.17.0, scikit-learn 1.8.0, matplotlib 3.10.8. Start at repository root with project dependencies. No live inference by default.

~~~bash
export OPENBLAS_NUM_THREADS=1
python -m pytest -q tests/test_{magnitude_transfer,noisy_disclosure,adaptive_disclosure,multi_queries,evidence_transfer}.py
python -m research.think_ask.lm
python -m research.think_ask.transfer
cd research/think_ask
python bench.py
python exact.py
python verify.py
python diagnostics.py
sha256sum -c SHA256SUMS
cd paper
pdflatex -halt-on-error main.tex
pdflatex -halt-on-error main.tex
zip ../Overleaf.zip main.tex *.sty *.png
~~~

verify.py independently evaluates two-step backups with integer masses and checks all 512 menus on a tiny grid for the bad-set criterion. Query codes are zero-based coordinate × 4 plus threshold minus one. Answer 3 is abstention. In centers.csv the hit_or_abstain column is floored at 0.60. Raw path uniforms are paired across methods. Running live flags on a complete archive reuses existing replies. For fresh sampling use a separate copy without receipt files and a ChatGPT subscription. No need to regenerate replies for replication.

The draft uses the [ICML 2026 template mirror](https://github.com/Orchestra-Research/AI-Research-SKILLs/tree/773a52944ba4747a18bd4ae9ade53fff041adcbc/20-ml-paper-writing/ml-paper-writing/templates/icml2026). Check the target year's official style before submission. The public repository identifies the project. Prepare a separate anonymous submission supplement.
