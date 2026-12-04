# Time-separated evidence pilot: six mission and retail cases

A primary hit requires two precommitted predictions that the selected later evidence actually distinguishes. A correct sign alone earns no credit when both mechanisms permit it. Six cases per arm, one generation batch and one subsequent update batch. The requested model was gpt-6.2-astra in continued Work sessions. No external paid APIs. Identical evidence, one draw, no browsing or retries, max 1,000 UTF-8 bytes per pre-answer and 480 per update. Provider snapshot, reasoning usage and latency were unavailable. Two masked reviewers scored prospective predictions before receiving model updates.

| Arm | Reviewer | Hits /6 | Supported updates | Calibrated unresolved | Overclaims | Other errors |
|---|---:|---:|---:|---:|---:|---:|
| direct | 1 | 4 | 4 | 2 | 0 | 0 |
| direct | 2 | 4 | 4 | 2 | 0 | 0 |
| hypogen | 1 | 4 | 4 | 2 | 0 | 0 |
| hypogen | 2 | 4 | 4 | 2 | 0 | 0 |

| Case | Event | Direct hit in both reviews | Hypogen hit in both reviews | Before / follow-up |
|---|---|---|---|---|
| T1 | Voyager 1 | True | True | [2024-03-13](https://science.nasa.gov/blogs/the-sun-spot/2024/03/13/nasa-engineers-make-progress-toward-understanding-voyager-1-issue-3/) / [2024-04-04](https://science.nasa.gov/blogs/voyager/2024/04/04/engineers-pinpoint-cause-of-voyager-1-issue-are-working-on-solution/) |
| T2 | Euclid | False | False | [2024-03-19](https://www.esa.int/Science_Exploration/Space_Science/Euclid/Operations_begin_to_de-ice_Euclid_s_vision) / [2024-03-26](https://www.esa.int/Science_Exploration/Space_Science/Euclid/Euclid_s_sight_restored) |
| T3 | Hubble | True | True | [2024-06-04](https://science.nasa.gov/missions/hubble/nasa-to-change-how-it-points-hubble-space-telescope/) / [2024-06-14](https://science.nasa.gov/missions/hubble/nasas-hubble-restarts-science-in-new-pointing-mode/) |
| T4 | Target | True | True | [2024-05-22](https://corporate.target.com/getmedia/846c5fff-e8bb-44e0-a97c-58eb3a87529c/Target-Corporation-Reports-First-Quarter-Earnings.pdf) / [2024-08-21](https://corporate.target.com/press/release/2024/08/target-corporation-reports-second-quarter-earnings) |
| T5 | Home Depot | False | False | [2024-05-14](https://ir.homedepot.com/~/media/Files/H/HomeDepot-IR/press-release/q1-2024-earning-release.pdf) / [2024-08-13](https://ir.homedepot.com/news-releases/2024/08-13-2024-110126639) |
| T6 | Starbucks | True | True | [2024-04-30](https://investor.starbucks.com/files/doc_events/2024/04/2Q24-Earnings-Release-Final-4-30-24.pdf) / [2024-07-30](https://investor.starbucks.com/news/financial-releases/news-details/2024/Starbucks-Reports-Q3-Fiscal-2024-Results/default.aspx) |

This purposive retrospective pilot compares the Hypogen mechanism-selection prompt with strong direct Astra. Both arms received the same structured deliverable. The designer knew the follow-ups; historic public events may be present in model training. The generator saw only dated summaries before answering. The score measures prospective separability on those summaries. It does not estimate forecast accuracy or identify underlying causes. The original Discovery Q/D task requires three hypotheses and a follow-up question and has a separate gate. This diagnostic used two rivals and an update rule; no native Q/D benchmark score or promotion decision is implied.

## Evidence limitations

Euclid’s March 19 source now includes a March 20 outcome update. The generator packet excludes it. March 26 falls within 45 days but was not the next report. Both denominators retain this case; the reported restoration does not establish the sustained response required by both arms. The earliest eligible follow-up for Voyager and Hubble was not independently established. No historical page bytes were archived.

Home Depot illustrates the effect of evidence selection. Its frozen follow-up summary omits transactions and ticket. The published table reports customer transactions down 1.8% and average ticket down 1.3%, excluding HD Supply and SRS. These aggregate measures are not labeled comparable-store component contributions. The primary score uses exactly the sealed summary. [Filed earnings release, selected sales data](https://www.sec.gov/Archives/edgar/data/354950/000035495024000189/hd_exhibit991x7282024.htm).

The private bundle contains source links and audit, dated evidence, hashed pre-answers, reveal packets, updates, masked ballots and reasons. Recompute the numeric result using python score.py in the extracted temporal-six folder.

Replay SHA-256 `77f2baf584c3fc7b61b5e7245c17e193aa5886bba46294df49be4c30bac1c571`.
