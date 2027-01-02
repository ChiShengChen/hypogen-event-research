# Hypogen financial research data and results

This index links the frozen datasets and results for the latest studies. CRPS values from different cohorts are not directly comparable.

| Study | Test cohort | Primary findings |
| --- | --- | --- |
| [V16](news_v16/README.md) | 20 issuers, 100 windows | Accounting scenarios and conditional AI utility. The historical archive contains DOCU guidance extraction errors documented in V17. |
| [V17](news_v17/README.md) | 20 issuers, 20 calibration and 80 test windows | V17 CRPS 1.66178, V16 1.66114, fixed half mixture 1.63200. |
| [V18](news_v18/README.md) | 20 new issuers, 100 test windows | Native Astra 2.71555, V18 2.80445. Seasonal baseline replaces quarterly guidance. |
| [V19](news_v19/README.md) | 30 new issuers, 150 test windows | Astra 3.77409, Astra + V19 4.01428, native Sol 4.34387 under equal visible token limits. Paired uncertainty intervals for Astra + V19 versus Sol include zero. |

Each directory contains `releases.json` for financial observations, `prompts.json` for blinded prompts, `seal.json` for original CLI replies, `results.json` for replayed metrics, and protocol and method documentation. V18 and V19 also include `cases.csv`, filing verification and per-company answer files. See each README for the cohort, corrections, scoring and limitations. Raw SEC filing HTML is not included; source URLs and hashes are provided for verification.
