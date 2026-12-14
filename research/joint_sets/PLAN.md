# Joint Hypothesis Set Optimization

Engineering protocol · 2026-12-15 · base 9ac74cb. The use case is a research analyst choosing a shortlist under an evidence budget. A check is a manually adjudicated observation. We make no claim that model confidence estimates a calibrated financial probability.

## Design

- Use all eligible V12 sources plus individually eligible saved branch hypotheses. Do not duplicate the four seeded stance groups. Preserve the original report, shortlist, tree and all earlier sessions. Keep the candidate scope explicit. Use exact inference on a bounded active set of up to 12 cards and select zero to three.
- Model nonexclusive binary claims with a directed acyclic Bayesian network. Baselines, edge odds ratios, observation reliability, availability and cost are editable assumptions. Tree lineage and shared citations are useful review cues. They supply no extra independent observations. No automatic link from citation overlap to causal influence.
- Maintain the whole joint distribution. For observation b at node i multiply every assignment's weight by its conditional likelihood and renormalize. Do not count the same signal twice. An inconclusive check consumes its price and leaves probabilities alone.
- Optimize expected utility over complete feasible sets, including the empty set. Reward supported correct claims, coverage of at least one correct claim, and covered stances. Charge for false claims, reading effort and overlapping sources on simultaneously true claims.
- Evaluate the expected best decision after each check, deduct current utility and the check cost. Include stopping now at every step. Offer one-step or two-step planning and reevaluate after every recorded answer. Guard the remaining budget and version on the server. Show the predicted branches, individual probabilities, selected set, next check or stop reason, and replayable audit log.

## Verification before rollout

1. Check normalization, forward and reverse propagation, absence of propagation without edges, cycle rejection, invalid evidence, repeated observations, budget enforcement, abstention, stale writes and immutable report revisions. Verify exact decision values against independent enumeration on small worlds.
2. On constructed networks compare expected utility of stopping immediately, fixed nonadaptive queries, one-step VOI and adaptive two-step planning under the same maximum of two queries. Sum over all answer branches. Include uninformative and expensive checks. This checks the controller on its assumed model. It cannot show improvements in real forecast accuracy.
3. Replay the frozen ASML report with explicitly hypothetical settings and responses. Include a concrete numerical example where learning about one claim changes another. Keep interventions separate from historical facts and from the earlier A0–A6 study.
