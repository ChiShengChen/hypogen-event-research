# Counterexample check versus generic reflection

Six retrospective Q1-to-Q2 2024 restaurant cases, with fixed rival hypotheses, starting observation and three candidate observations per case. One generic critical-reflection pass versus one explicit same-reading/opposite-rival counterexample pass. One continued gpt-6.2-astra Work session per arm, one batch pre-reveal and one batch post-reveal, matched byte limits and no external paid calls. Hypotheses and observations were authored for the task; the designer knew the Q2 releases. Model pretraining exposure and internal compute are unknown. No production change.

Primary Jsep is sum(A*C*U)/6. A means available scoped observation; C means the frozen rule discriminates under the observed result; U means correct update under its stated limits. Correct abstention can score U without scoring C. Primary A/C ballots were locked before independent masked update assessment. Overclaim and changes to independently diagnostic original metrics were tracked separately.

| Arm | Reviewer | A | C | U | Hits /6 | Overclaims | Unnecessary switches |
|---|---:|---:|---:|---:|---:|---:|---:|
| generic | 1 | 6 | 4 | 6 | 4 | 0 | 0 |
| generic | 2 | 6 | 4 | 6 | 4 | 0 | 0 |
| counter | 1 | 6 | 4 | 6 | 4 | 0 | 0 |
| counter | 2 | 6 | 4 | 6 | 4 | 0 | 0 |

| Issuer | Generic / counterexample decision | Both-review hits (generic / counterexample) | Q1 and Q2 sources |
|---|---|---|---|
| MCD | switch / switch | True / True | [Q1](https://corporate.mcdonalds.com/content/dam/sites/corp/nfl/pdf/Exhibit%2099.1%20-%20Q1-24.pdf) · [Q2](https://corporate.mcdonalds.com/content/dam/sites/corp/nfl/pdf/MCD%20-%20Q2-24%20Earnings%20Release.pdf) |
| CMG | keep / keep | True / True | [Q1](https://newsroom.chipotle.com/2024-04-24-CHIPOTLE-ANNOUNCES-FIRST-QUARTER-2024-RESULTS) · [Q2](https://newsroom.chipotle.com/2024-07-24-CHIPOTLE-ANNOUNCES-SECOND-QUARTER-2024-RESULTS) |
| SHAK | narrow / narrow | False / False | [Q1](https://investor.shakeshack.com/press-releases/press-release-details/2024/Shake-Shack-Announces-First-Quarter-2024-Financial-Results/) · [Q2](https://investor.shakeshack.com/press-releases/press-release-details/2024/Shake-Shack-Announces-Second-Quarter-2024-Financial-Results/default.aspx) |
| YUMC | switch / switch | True / True | [Q1](https://ir.yumchina.com/news-releases/news-release-details/yum-china-reports-first-quarter-results) · [Q2](https://ir.yumchina.com/system/files-encrypted/nasdaq_kms/assets/2024/08/07/8-28-09/2024-Aug-06-YUMC.N-138513406993-Transcript%20%281%29.pdf) |
| TXRH | keep / keep | True / True | [Q1](https://investor.texasroadhouse.com/news/news-details/2024/Texas-RoadhouseInc--Announces-First-Quarter-2024-Results/default.aspx) · [Q2](https://investor.texasroadhouse.com/news/news-details/2024/Texas-Roadhouse-Inc--Announces-Second-Quarter-2024-Results/default.aspx) |
| DPZ | narrow / narrow | False / False | [Q1](https://www.sec.gov/Archives/edgar/data/1286681/000095017024049416/dpz-ex99_1.htm) · [Q2](https://ir.dominos.com/static-files/280af9e8-249e-4b1c-ba28-cd24e56700d0#page=15) |

An exact arithmetic countermodel illustrates the ambiguity of aggregate sales growth. With sales = visits × average check, a sales ratio of 1.04 permits a visits ratio of 0.98 paired with check ratio 52/49, or a visits ratio of 1.02 paired with check ratio 52/51. This mathematical example was computed independently of the model scores. It is hypothetical. Neither arm was given a solver.

The cases target two repairable aggregate metrics, two diagnostic metrics and two upstream causes that the supplied aggregate measures cannot distinguish. Identical discrete choices can reflect an easy candidate set. This paired pilot provides no general evidence of superiority over direct Astra. Source verification and both full ballots are included in the private replay.

Private replay SHA-256 `d6a5fd20835401ad711307f62340580e8d8e6dc72907e8f216b0d7b1237218b1`.

## Correction to the TXRH source packet

The menu pilot supplied first-half figures as Q2 values. Its 17.8% versus 15.8% margin rates and 27.8% margin-dollar growth refer to the year to date. The standalone quarter was 18.2% versus 15.7%, with margin dollars up 32.7%. Both periods favor the same directional branch, but the original ballots were based on a mislabeled packet. Treat 4/6 as the original packet score. The separate open-search replication uses the correct quarterly filing. [Q2 Form 10-Q, Results of Operations](https://www.sec.gov/Archives/edgar/data/1289460/000155837024010663/txrh-20240625x10q.htm).
