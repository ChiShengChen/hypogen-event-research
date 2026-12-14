# Do two feedback channels earn their second call?

**Decision record, 15 December 2026 (Taipei). Base d67f3b1.** Confirmatory follow-up to the post hoc 30/48 pool in PR #101. Commit before any new model requests. Version history records order, without independent registration. Keep V1 unchanged.

## What is held fixed

Twelve independent packets of eight new equations. Alternate gpt-6.1-terra and gpt-6.2-sol by packet index, starting with Terra. Both use low effort. These are two hosted aliases in the same model family. They receive disjoint tasks. Estimate a policy effect for an equal mixture of the two settings. Never infer a causal difference between models. Six packets per model are insufficient to establish model-specific efficacy.

Within each packet, randomly order four original linear and four new product tasks. NumPy default_rng(26121501). Each task draws 12 rows of 12 independent fair signs X. The known dictionary Z is X or the 12 cyclic products Z_j = X_j X_(j+1) with wraparound. Use the raw predictors in the prompt. The observation y = Zh* + noise has exactly three distinct terms with independent signs, noise −1,0,1 with masses .125,.75,.125. No pilot labels are used to select tasks. New rows and noise need not imply distinct coefficients. Binary monomials are orthonormal in expectation, so squared coefficient error equals excess MSE under fresh uniform signs for both dictionaries. This tests nonlinear input features with a supplied dictionary. It does not test discovery of unknown operators.

One tool-disabled, schema-constrained call produces the common draft D for eight tasks. Five separate fresh calls see D and the same evidence. C receives scalar RSS, G1 and G2 also receive Zᵀ(y−ZD), T1 and T2 also receive Zᵀy. Repeat prompts within each type are byte-identical with no slot name. Use random order (seed 26121502) for five revision calls. No trace sharing except the common original answer. An invalid draft maps to the empty equation for computing statistics and is ineligible for selection. Invalid answers count as misses with excess error 12 and infinite selection loss. A pool with no valid answer is a miss. Never retry invalid content. Archive all final answers and usage. Cap 80 invocations total including technical retries. Plan 72 scored calls, no setup request. Allow at most one technical retry per slot within the cap. If any model or slot remains unavailable, report partial evidence and withhold a confirmatory conclusion. No silent alias changes.

## Primary evaluation

Each policy spends exactly three calls conceptually, including D. Compare **GT** (one G plus one T) against **GG** and **TT**. Compute GT as the uniform average across the four Gᵢ,Tⱼ pairings. Each pairing selects its own minimum visible RSS from just D,Gᵢ,Tⱼ. Never select across the four pairs. Average over the two possible revision orders for all policies with draft first and earliest tie breaking. This integrates out slot/order randomness. No additional effective tasks or degrees of freedom. Also give the single predesignated G1,T1 pairing, with draft first then G1 then T1, and analogous fixed GG and TT. Record actual tokens, cache and seconds. This matches proposal counts, not token budgets. C provides only a two-call contrast.

Measure exact selected recovery of h*. Primary differences GT−GG and GT−TT in percentage points. For each, average within packet, then equally across packets. Use 20,000 paired percentile replicates stratified by alias (six packets within each, seed 26121503). Use two Bonferroni-adjusted 97.5% two-sided intervals. Claim superiority only if both lower bounds exceed zero. Report exact two-sided packet sign-flip sensitivity under symmetry, not as randomization inference. Do not select a convenient comparator after inspection. Report single revision recovery, number of distinct proposals, coverage (ever exact), coverage lost by selecting a wrong equation, coefficient error and G minus C averaged over G repeats as secondary outcomes. Include top correlations, one projected gradient step of size 1/12 for half RSS, orthogonal matching pursuit with three features then signs, and the exhaustive 1,760-equation RSS optimizer. Analyze model and dictionary strata descriptively.

## Why a mix might help

Given a context, latent law and incorrect draft, let p,q be conditional exact probabilities for independent G,T draws. Two-draw coverage satisfies

$$
C_{GT}-\tfrac12(C_{GG}+C_{TT})=\tfrac12(p-q)^2 .
$$

For an initially correct draft multiply both sides by zero. With selector losses m (ever exact but missed), subtract the analogous contrast of m. To beat both repeat policies the resulting **population average** contrast must exceed half the absolute difference between their selected accuracies. This identity assumes conditional independence for the probability interpretation. We will also check an exact finite-sample decomposition without that assumption, using the within-type repeat hits and all cross products. This is a signed estimate, not a nonnegative empirical guarantee. Shared model service behavior could violate independence.

## External and numerical tests

In a separate, offline experiment on the three previously frozen checkpoints, use the same 2+2 proposals via fresh independent Haar transformations, followed by either residual alignment to the common draft (G) or response alignment (T). Use 4,096 new episodes in each of four regimes (Gaussian, sign products, Gaussian with correlation 0.7, Gaussian with noise SD 2), seeds 26121511–14, noise SD .5 otherwise. No checkpoint changes. Also use the V1 Wine, WDBC and Digits protocol on a new stratified 60/40 split (seeds 26121521 for split and 26121522 for support permutation). The datasets themselves were used previously. Keep the support loss distinct from balanced accuracy on the untouched query partition of this run. Include matched pure, mixed and two unsteered Haar presentations plus the V1 classical controls. Report every regime. No pooling with hosted calls. External and numerical tests are descriptive. Record all adaptations and any further exploratory work separately.
