# Randomized residual display • new-sample test

The 8,192-context experiment uncovered a failure. After four deterministic residual reflections, 99.22% of proposals have previously appeared. Original plus four random independent reflections wins after RSS selection, 68.84% to 66.08%. The next test addresses repetition by randomizing **within the set of objective-preserving presentations that put the current residual along the same target**. It follows the trajectory analysis and is not the original protocol.

## Test before observing new outcomes

Use the same three frozen generators. Independently draw 4,096 Gaussian contexts and 4,096 binary contexts from model.draw with seeds 82001 and 82002 respectively. Use one initial proposal and exactly four further generator evaluations. Every round starts from the original rows and uses the latest raw equation as the anchor where applicable. Same visible squared loss, same original first proposal, keep earliest minimum. At each round draw a fresh Haar orthogonal matrix U using sign-corrected Gaussian QR, shared across randomized arms and checkpoints within episode. Use alternating target t of unit norm.

| Arm | Presentation of [X y] |
|---|---|
| fixed | Reflect the raw residual towards t as before |
| haar | U[X y] |
| static | Reflect Uy to t after applying U to the data |
| adaptive | Reflect U(y−Xh) to t after applying U to the data |

Record raw and selected recovery and repeat rates at each step. Quantify how often the true equation is ever proposed and then lost by selection. Report the independent-baseline identity 1−(1−p)^4 conditionally, never replace task-specific p by the marginal rate. No candidate scoring on held-out data. Gracefully return identity on a zero residual in the reflection step.

**Primary endpoint** is selected exact recovery in the Gaussian sample at step four (five proposals). Require randomized adaptive steering to beat **both** Haar and randomized static. Use simultaneous Bonferroni two-sided 97.5% paired percentile intervals (10,000 episode resamples, seed 82003), averaging checkpoints within each episode. A win requires both lower bounds positive. All other contrasts and the binary test are descriptive. This tests a bounded search policy. Neither a win nor a decrease in duplicates is evidence that a single revised proposal improves. Report the cost of matrix operations separately from generator calls. Haar is a deliberately strong control, independent single reflections from REPLICATION.md are a different distribution.
