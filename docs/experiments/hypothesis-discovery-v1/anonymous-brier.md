# Anonymous operating-margin probability backtest

A retrospective probability-calibration check with a frozen 50:50 blend. A single Astra Work batch used anonymous quarterly histories and returned one probability per eligible issuer. The history estimator is (prior increases + 1)/(observations + 2). Target is a strictly positive year-on-year operating margin change in the target standalone quarter. This tests post-processing of a numeric forecast, a different task from ranking causal hypotheses. The model saw no ticker, dates, answer keys or future results in its packet. Public data and model training exposure are not fully separable. No external paid inference.

| Method | Brier loss |
|---|---:|
| direct | 0.23474 |
| history | 0.30255 |
| blend | 0.26554 |
| constant | 0.25000 |

Blend versus direct: 3 wins, 0 ties, 7 losses. Mean paired loss difference +0.03080.

Blend versus history: 7 wins, 0 ties, 3 losses. Mean paired loss difference -0.03701.

Eligible 10 of 16 fixed issuers; positives 5. Excluded: MSFT, PG, JNJ, DE, IBM, NKE.

| Issuer | Quarter end | Outcome | Direct | History | Blend | Source |
|---|---|---:|---:|---:|---:|---|
| CAT | 2024-06-30 | 0 | 0.490 | 0.571 | 0.531 | [10-Q](https://www.sec.gov/Archives/edgar/data/18230/000001823024000045/0000018230-24-000045-index.htm) |
| LOW | 2024-05-03 | 0 | 0.730 | 0.857 | 0.794 | [10-Q](https://www.sec.gov/Archives/edgar/data/60667/000006066724000085/0000060667-24-000085-index.htm) |
| PEP | 2024-06-15 | 1 | 0.570 | 0.500 | 0.535 | [10-Q](https://www.sec.gov/Archives/edgar/data/77476/000007747624000042/0000077476-24-000042-index.htm) |
| HD | 2024-04-28 | 0 | 0.340 | 0.500 | 0.420 | [10-Q](https://www.sec.gov/Archives/edgar/data/354950/000035495024000152/0000354950-24-000152-index.htm) |
| CSCO | 2024-04-27 | 0 | 0.590 | 0.500 | 0.545 | [10-Q](https://www.sec.gov/Archives/edgar/data/858877/000085887724000007/0000858877-24-000007-index.htm) |
| AAPL | 2024-06-29 | 1 | 0.680 | 0.643 | 0.661 | [10-Q](https://www.sec.gov/Archives/edgar/data/320193/000032019324000081/0000320193-24-000081-index.htm) |
| WMT | 2024-04-30 | 1 | 0.530 | 0.571 | 0.551 | [10-Q](https://www.sec.gov/Archives/edgar/data/104169/000010416924000105/0000104169-24-000105-index.htm) |
| TGT | 2024-05-04 | 1 | 0.550 | 0.429 | 0.489 | [10-Q](https://www.sec.gov/Archives/edgar/data/27419/000002741924000129/0000027419-24-000129-index.htm) |
| KO | 2024-06-28 | 1 | 0.640 | 0.429 | 0.534 | [10-Q](https://www.sec.gov/Archives/edgar/data/21344/000002134424000044/0000021344-24-000044-index.htm) |
| SBUX | 2024-06-30 | 0 | 0.520 | 0.500 | 0.510 | [10-Q](https://www.sec.gov/Archives/edgar/data/829224/000082922424000042/0000829224-24-000042-index.htm) |

All issuers refer to one calendar window, so this is not independent evidence across regimes. Strict pre-start filing cutoff leaves out the immediately preceding quarter if its results were published later. Only standalone 10-Q quarters are included; Q4 is generally absent. Input selection and retrospective XBRL extraction are engineering assumptions. The blend uses the exact same model answer as the direct arm; it is not an independent Hypogen generation. Production status unchanged.

Replay SHA-256 `4ccb93071edf3789dff840051b208e2d44d790e4fe6139e99600cf291b82660b`.
