# Feasibility check on the second Discovery cohort

The candidate adds one instruction to verify observational prerequisites and specify a feasible fallback when coverage or access is uncertain. The previous pilot identified assumed coverage in TESS and illumination geometry in Dinkinesh. These six development cases were reused. Four answer sets were frozen. One new full-batch generation and two separately masked five-way reviews used the same continued Work sessions as before (requested gpt-6.2-astra). A new full answer draw and prior exposure limit causal attribution. No external paid calls. The 8,500-byte output ceiling was enforced; provider compute and snapshot were unavailable.

| Method | Q /12 | D /8 | Feasibility R1 /2 | Feasibility R2 /2 | Alignment /2 | Mechanisms /3 |
|---|---|---|---|---|---|---|
| direct | 11.92 | 7.50 | 1.33 | 1.67 | 2.00 | 3.00 |
| reflection | 12.00 | 7.42 | 1.33 | 1.83 | 2.00 | 3.00 |
| diverse | 12.00 | 7.50 | 1.33 | 1.67 | 2.00 | 3.00 |
| hypogen | 12.00 | 7.67 | 1.50 | 1.83 | 2.00 | 3.00 |
| candidate | 12.00 | 8.00 | 2.00 | 2.00 | 2.00 | 3.00 |

Candidate minus previous Hypogen. Each case mean uses two ballots.

| Case | Q difference | D difference | Feasibility difference |
|---|---|---|---|
| F01 | 0.00 | 1.00 | 1.00 |
| F02 | 0.00 | 0.00 | 0.00 |
| F03 | 0.00 | 0.00 | 0.00 |
| F04 | 0.00 | 0.50 | 0.50 |
| F05 | 0.00 | 0.50 | 0.50 |
| F06 | 0.00 | 0.00 | 0.00 |

Candidate comparisons from the native scorer. Each review requires Q and D gains of at least 0.5 plus passing guard axes.

| Control | Review | Q difference | D difference | Guards | Pass |
|---|---|---|---|---|---|
| direct | 1 | 1/6 | 2/3 | True | False |
| direct | 2 | 0 | 1/3 | True | False |
| reflection | 1 | 0 | 5/6 | True | False |
| reflection | 2 | 0 | 1/3 | True | False |
| diverse | 1 | 0 | 2/3 | True | False |
| diverse | 2 | 0 | 1/3 | True | False |

Pilot gate passed: False. Dataset SHA-256: bc7aa213e4fdaf97074ca39dc934e49ae13300f8a80c0679e3032ad90ef87562.

Replay: set PYTHONPATH to the PR checkout and run python dv-feasible/evaluate.py pack, python dv-feasible/evaluate.py score and python dv-feasible/reporting.py in order. The bundle includes the previous cohort, full requests and answers, both masked packets, reasons and assignment keys.

Replay SHA-256 `26b4ebd0a33bc9d8a0a983e28088d3325c85e009c09513ec74bdec97f2d62fa3`.
