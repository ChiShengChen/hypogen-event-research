# Fixed native final-stage benchmark

Use the archived exploratory six cases and both original two-action histories from the merged 721 replay bundle. Dataset SHA-256 4844f102d8750d4b91f736fe5ea7fe837270349c04a9b65b3381fbd8a4592210. All earlier request packets are unchanged. A local opt-in final_scope_v1 patch appends the metric/eligible-population and action-status scope instruction only to Hypogen's final-stage request. Its comparator is the original claim_evidence_obligations_v1 prompt on this archive. Reuse each arm's own acquisition history. The direct prompt, response schema, action cap, evidence and scorer remain frozen. Regenerate one final response for each arm. No semantic retries. Use the native replay scorer: correct status, all required reference evidence IDs, only visible IDs, and all case targets correct for an exact case. This is a mechanical development regression, not independent semantic review.

| Arm | Correct cases | Correct targets | False exclusions |
|---|---:|---:|---:|
| Direct Astra | 6/6 | 18/18 | 0 |
| Archived Hypogen policy, fresh response | 5/6 | 17/18 | 1 |
| Candidate final-scope instruction | 5/6 | 17/18 | 1 |

The same unresolved target was incorrectly ruled out in both Hypogen runs. Candidate gain versus the control is zero; versus direct the deficit is one case and one target. Reject under the preregistered strict improvement requirement. Do not deploy. Prior historical direct output on these cases had one false exclusion; rerunning one final draw changes that result. No claim of stable superiority, full new end-to-end run, fresh source selection or change in Q/D. Raw responses, scorer driver, local candidate patch and protocol are in the private replay archive. The prior merged 721 archive supplies the earlier stages and dataset.