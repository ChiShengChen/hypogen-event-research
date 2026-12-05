# Open observation selection from full quarterly filings

The same six historical restaurant cases and fixed H1/H2 pairs used in the menu pilot were retained. The original metric and all suggested observations were removed. Both continued Astra generation sessions were different from the two writers in the menu pilot. One generic-reflection pass was compared with one explicit counterexample pass. Each writer searched the same full Q1 Form 10-Q per case. Both pre-answers were hash-sealed before Q2 filings were provided. Two continued independent reviewers searched the Q2 filings and evaluated separately masked plans before seeing the updates. The archive contains all twelve original SEC documents and searchable text, frozen inputs, masks, model outputs, reviewer reasons, and calculation scripts. Same input data and output ceilings; actual search effort and provider token telemetry were not metered. No paid API calls.

| Method | Review | Available | Discriminates | Correct update | Jsep hits /6 | Overclaim |
|---|---:|---:|---:|---:|---:|---:|
| generic | 1 | 6 | 4 | 6 | 4 | 0 |
| generic | 2 | 6 | 4 | 6 | 4 | 0 |
| counter | 1 | 6 | 4 | 6 | 4 | 0 |
| counter | 2 | 6 | 4 | 6 | 4 | 0 |

| Issuer | Generic hits R1/R2 | Counterexample hits R1/R2 | Q1 and Q2 filings |
|---|---|---|---|
| MCD | 1/1 | 1/1 | [Q1](https://www.sec.gov/Archives/edgar/data/63908/000006390824000092/mcd-20240331.htm) · [Q2](https://www.sec.gov/Archives/edgar/data/63908/000006390824000123/mcd-20240630.htm) |
| CMG | 1/1 | 1/1 | [Q1](https://www.sec.gov/Archives/edgar/data/1058090/000105809024000015/cmg-20240331.htm) · [Q2](https://www.sec.gov/Archives/edgar/data/1058090/000105809024000032/cmg-20240630.htm) |
| SHAK | 0/0 | 0/0 | [Q1](https://www.sec.gov/Archives/edgar/data/1620533/000162053324000040/shak-20240327.htm) · [Q2](https://www.sec.gov/Archives/edgar/data/1620533/000162053324000086/shak-20240626.htm) |
| YUMC | 1/1 | 1/1 | [Q1](https://www.sec.gov/Archives/edgar/data/1673358/000095017024055031/yumc-20240331.htm) · [Q2](https://www.sec.gov/Archives/edgar/data/1673358/000095017024094324/yumc-20240630.htm) |
| TXRH | 1/1 | 1/1 | [Q1](https://www.sec.gov/Archives/edgar/data/1289460/000155837024006603/txrh-20240326x10q.htm) · [Q2](https://www.sec.gov/Archives/edgar/data/1289460/000155837024010663/txrh-20240625x10q.htm) |
| DPZ | 0/0 | 0/0 | [Q1](https://www.sec.gov/Archives/edgar/data/1286681/000095017024049419/dpz-20240324.htm) · [Q2](https://www.sec.gov/Archives/edgar/data/1286681/000095017024084431/dpz-20240616.htm) |

Literal quotation checks confirm a string occurs on its stated extracted line. Semantic scope is assessed separately by the reviewers.
- generic: Q1 6/6 and Q2 6/6 exact line matches.
- counter: Q1 6/6 and Q2 6/6 exact line matches.

Jsep = mean(A × C × U), fixed N=6 per arm and reviewer. A correct unresolved update scores U and can still score zero for Jsep. These are retrospective, related cases with researcher-supplied rivals. Prior rubric exposure, small N, and changed source coverage preclude treating differences versus the menu pilot as a causal menu effect. No production promotion decision or comparison to unprompted direct Astra.

## Correction to the TXRH source packet

The menu pilot supplied first-half figures as Q2 values. Its 17.8% versus 15.8% margin rates and 27.8% margin-dollar growth refer to the year to date. The standalone quarter was 18.2% versus 15.7%, with margin dollars up 32.7%. Both periods favor the same directional branch, but the original ballots were based on a mislabeled packet. Treat 4/6 as the original packet score. The separate open-search replication uses the correct quarterly filing. [Q2 Form 10-Q, Results of Operations](https://www.sec.gov/Archives/edgar/data/1289460/000155837024010663/txrh-20240625x10q.htm).

Archive SHA-256 `724efb42e97443e1d73f1495da4d466a599b261a0b42a84bc055be78a6efb1ef`.
