# When to Think and When to Ask · V2

[ICML paper](paper/main.pdf) · [Overleaf](Overleaf.zip) · [Prior art](LITERATURE.md) · [V1 experiments](../README.md) · [Offline reproduction](#reproduce)

**A small win over every individual baseline reversed against a calibrated selector.** Predicting whether to pay for deeper planning improves average net reward in two synthetic studies. A regime table then won on fresh matrices after receiving data on the same channel and price menu. On native classification tasks the result was mixed. We do not claim general superiority or real-world savings.

| Independent evaluation | Proposed | Best named comparison | Relative change | Paired difference × 1,000 [95% interval] |
|---|---:|---:|---:|---:|
| [Primary](contrasts.csv), 240 matrices | .658413 | learned confidence .658047 | +0.0557% | +.366 [.084, .688] |
| [Replication](replication_summary.csv), 180 matrices | .651235 | depth-5 tree .651071 | +0.0252% | +.164 [.010, .332] |
| [Matched challenge](challenge_summary.csv), 180 matrices | .654825 | six-way lookup .655455 | −0.0961% | −.630 [−.819, −.396] |
| [Digits](external.csv), 719 records | .764388 | myopic .763827 | +0.0734% | +.561 [−3.352, 4.583] |
| [WDBC](external.csv), 228 records | .902704 | myopic .908220 | −0.6073% | −5.516 [−10.642, −.783] |

Differences are in net reward, not accuracy. Bootstrap resampling keeps all conditions and seeds of each matrix together within dimension. Primary and replication intervals use Bonferroni adjustment across four and six contrasts respectively. The challenge has one designated contrast. Native test intervals are descriptive, clustered by record. No comparison pools studies. In challenge_summary the rows are proposed, six-way, two-way and myopic in that order.

## Chronology and controls

1. [Primary lock](https://github.com/ChiShengChen/hypogen-event-research/commit/d5f327e4cb7f8b9b0e27d084476ed9edcef4f299). Train on 400 independent matrices, dimensions 3–6, test on new ternary matrices of dimension 7, 8 and 10. Root features see only a one-step scan, pricing and channel. Model fits, seed effects and costs in [study.py](study.py), [seeds.csv](seeds.csv), [scores.csv](scores.csv), [sensitivity.csv](sensitivity.csv).
2. [Native transfer lock](https://github.com/ChiShengChen/hypogen-event-research/commit/c78604ff212494ec1bb1f86f4b9015c1537476ee). Two original classification targets after the primary outcome. No router retraining on external labels. The empirical neighborhood posterior misestimated planning gains. On WDBC mean gross reward gain was +.001416 under the posterior and −.004705 on the actual labels. This is a benchmark with simulated measurements and no clinical validation.
3. [Replication lock](https://github.com/ChiShengChen/hypogen-event-research/commit/5443d66e7c371b410852e68e4747a6aa0de08d6b). Fully cross noise, correlation and price on 180 additional matrices. The compact tree and channel-only forest were exploratory in the first study. Both were specified before replication. The proposed router beat all six on average but ranked first in **0/18** individual regimes. That breakdown was inspected after scoring.
4. [Matched-regime challenge lock](https://github.com/ChiShengChen/hypogen-event-research/commit/5d7cafa85caa977fd0a82d660107b0c6d960d8da). Select the strongest non-proposed baseline per regime on replication only. [Selections](lookup.csv) use myopic in 14 cells, the compact tree in three, and the V1 threshold in one. The lookup beats the router on a fresh sample even when any single regime is omitted. It receives extra matched calibration data and pays no table overhead. Break-even lookup fee is .000630 per case. The simpler table choosing only between always deep and myopic also wins by .000336. The comparison conditions on this particular table and does not estimate the cost of learning it.

![Paired estimates and held-out dimensions](paper/transfer.png)
![Eighteen replication regimes](paper/regimes.png)

## Interpretation

Think reoptimizes the first of two tests using optimal continuation. It does not add new evidence. Ask buys a noisy threshold. Stop predicts and Abstain earns .60. Every correct choice earns one, a mistake zero. The .01 price of planning and .001 learned-router fee are reward assumptions. The fee is charged even when no planning occurs. Oracle knows the true difference in expected values without paying to evaluate it, then pays the planning charge if applicable. It has no access to the particular sampled label.

The matched sample has empirical oracle gain .002984 per case and best regime-only switch gain .001144. The residual .001840 is potential instance value assuming perfect routing, measured on evaluation labels. It is not achieved. A matched parity construction in the paper makes the limitation concrete. All single-test label laws can agree while planning gains differ by .216. It requires a restricted test menu. A cheap upper certificate safely skips 2.85% of primary rows, too few to explain most of the gain.

[Dependence intervention](mechanism.csv) removes queries with constant truthful answers and re-solves both policies. A known answer can reveal a shared error bit. The average deep reward loss at flip .2, correlation .8 and price .02 is .000409, even though the headroom over myopic increases. This is exploratory and uses the primary supports.

[CPU profile](costs.csv) measured process time on Linux x86_64 with single-thread BLAS. After a common scan, deep backup averaged about 936 microseconds per row. Feature extraction for the proposed gate cost about 269 microseconds and batch prediction 8.8. At a linear conversion where a full mean backup costs .01, gain over myopic drops to .000551 vs .003226 for the compact tree. Python single-row forest inference was slower than full backup. Hardware, batching and implementation matter. Original [training feature/label time](label_time.csv) was 7.21 CPU seconds, plus about 3.02 per proposed fit. The primary reward excludes offline training and matched-table calibration.

## Reproduce

From this directory, Python 3.12.16 with numpy 2.3.5, scipy 1.17.0, scikit-learn 1.8.0, matplotlib 3.10.8 and pytest. No credentials, network, GPU or paid inference needed. All V2 models are numerical regressors. V1 language model receipts remain separate.

~~~bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python study.py
python report.py
python audit.py
python external.py
python mechanism.py
python replicate.py
python challenge.py
python validate.py
python -m pytest -q checks.py
sha256sum -c SHA256SUMS
# Optional local timing, keep separate from original machine receipts
python label_time.py > local_label_time.csv
cp costs.csv costs_original.csv
python costs.py
mv costs.csv local_costs.csv
mv costs_original.csv costs.csv
# Build in paper/ with a full TeX Live installation
cd paper
pdflatex -halt-on-error main.tex
pdflatex -halt-on-error main.tex
zip ../Overleaf.zip *.tex *.sty *.png
~~~

* Compressed raw banks contain X, A and observed centers by dimension. Posterior membership and all truth tables can be regenerated without the sampled index. Row traces in train, test, replication and challenge CSV gzip files include query paths and exact expected scores. Query codes start at zero, use four thresholds per coordinate, and −1 means stop or abstain. Primary forecasts are in predictions.csv. In the other traces forecasts are included by model and seed. Forest models are regenerated from the immutable training set and seeds.
* audit.py uses explicit flip-pattern integer arithmetic on all 15,680 initial records. validate.py checks later banks, every 17th backup in both new draws, the certificate across both draws, and observed cost identities. checks.py covers the parity example, split isolation, selected policies and the locked score.
* External files digits.csv.gz and wdbc.csv.gz contain dataset IDs, labels, features, predicted and realized scores, paths and router forecasts. Reference records and truth-table construction are deterministic from sklearn. [Digits](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits) and [WDBC](https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic) are UCI datasets. The sklearn Digits subset is split anew. No patient-level inference is intended.
* PDF uses the ICML 2026 template already archived in V1. Verify year-specific instructions and anonymize the repository before submission. The public repository is not a blinded supplement.
