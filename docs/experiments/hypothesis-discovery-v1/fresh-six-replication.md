# Discovery v1 replication on six additional NASA mission events

The previous mechanism-selection instruction was locked before generation. Four continued Astra Work sessions each generated one batch on the same six new cases. Two independent continued reviewer sessions received masked, separately shuffled responses. All sessions had experience with the previous cohort. No external paid API calls. The common visible output ceiling was 8,500 UTF-8 bytes; internal compute and exact model snapshot are unavailable.

| Generation method | Q /12 | D /8 | Alignment /2 | Mechanisms /3 |
|---|---:|---:|---:|---:|
| direct | 11.92 | 7.67 | 2.00 | 3.00 |
| reflection | 12.00 | 7.67 | 2.00 | 3.00 |
| diverse | 12.00 | 7.58 | 2.00 | 3.00 |
| hypogen | 12.00 | 7.83 | 2.00 | 3.00 |

| Control | Review | Hypogen Q gain | Hypogen D gain | Guards | Pass |
|---|---:|---:|---:|---|---|
| direct | 1 | 1/6 | 1/6 | True | False |
| direct | 2 | 0 | 1/6 | True | False |
| reflection | 1 | 0 | 1/3 | True | False |
| reflection | 2 | 0 | 0 | True | False |
| diverse | 1 | 0 | 1/3 | True | False |
| diverse | 2 | 0 | 1/6 | True | False |

| Case | Mission | Q gain vs direct | D gain vs direct | Mechanism count gain |
|---|---|---:|---:|---:|
| F01 | TESS | +0.00 | +0.00 | +0.00 |
| F02 | InSight | +0.00 | +1.00 | +0.00 |
| F03 | Juno | +0.50 | +0.00 | +0.00 |
| F04 | K2 | +0.00 | +0.00 | +0.00 |
| F05 | Dinkinesh | +0.00 | +0.00 | +0.00 |
| F06 | SOFIA | +0.00 | +0.00 | +0.00 |

The native pilot gate requires gains of at least 0.5 on both Q and D in each review against each control plus the original guards. Gate outcome: False. This purposive second development cohort covers six previously unused mission events. Public-event exposure in pretraining is unknown. It evaluates prompted Hypogen, without estimating forecast accuracy or general population performance.

Dataset SHA-256 `bc7aa213e4fdaf97074ca39dc934e49ae13300f8a80c0679e3032ad90ef87562`.

| Axis (0–2) | Direct | Reflection | Diverse | Hypogen |
|---|---:|---:|---:|---:|
| novelty | 2.00 | 2.00 | 2.00 | 2.00 |
| mechanism | 1.92 | 2.00 | 2.00 | 2.00 |
| falsifiability | 2.00 | 2.00 | 2.00 | 2.00 |
| alignment | 2.00 | 2.00 | 2.00 | 2.00 |
| utility | 2.00 | 2.00 | 2.00 | 2.00 |
| grounding | 2.00 | 2.00 | 2.00 | 2.00 |
| focus | 2.00 | 2.00 | 2.00 | 2.00 |
| discrimination | 2.00 | 1.83 | 2.00 | 2.00 |
| feasibility | 1.67 | 1.83 | 1.58 | 1.83 |
| update | 2.00 | 2.00 | 2.00 | 2.00 |

The private replay includes the original cases, answers, review reasons, assignment maps, hash receipts, and the independent source audit. The latter checked displayed publication dates rather than archived historical web bytes.

Replay SHA-256 `8409d2a840e3257f503a73afd178936bd08ee7249c31353d085fae2587266766`.
