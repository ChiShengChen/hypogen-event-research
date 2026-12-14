# Study plan | adaptive thresholds under cancellation

Base ddb32022b1c7a57bcf3877887f694ae166c239a9. This is a theory-led study. Small integer sanity checks, the source datasets and previous Hypogen results were already seen. This document records the proposed scope before the new solver and benchmarks. It is not independent registration.

## Question and predictions

A world has n signed coordinates bounded by B. The aggregate is within epsilon of zero. The largest magnitude exceeds the second largest by at least gamma > 0. Buy one binary signed or absolute coordinate threshold at a time. No cross-coordinate questions. Count the worst-case number needed to name the largest coordinate without error. Assume the domain is nonempty.

* With three coordinates, signs suffice below epsilon = gamma. At equality and above, predict exactly 2 floor(B/gamma) fixed questions, versus logarithmic adaptive depth. Try to falsify each boundary.
* With four or more coordinates, even exact cancellation permits hard swaps. Seek a matching order of growth and a bounded-round interpolation. Separate the case of independent error from persistent mistakes.
* A real application may lack a promised margin. Compare sign-only answers, full resolution, adaptive interval refinement and a sufficient sign certificate with fallback on the same integer data. A tie permits any maximizer in this separate test. No prediction of future returns.

## Checks and reporting

1. Solve small integer domains independently using separation of differently labelled worlds and recursive minimax trees. Include signed cuts, ties excluded by the promise, empty domains excluded explicitly. Record grid sizes and computational limits.
2. Check constructive policies on exhaustive grids and arithmetic witnesses at larger scales. Distinguish analytic bounds, exhaustive optima, and measured costs. Count raw binary answers under noise. Include a repeat-copy negative control and declare all settings.
3. Use all 113 existing rows of P,V,F in benchmarks/evidence_transfer.csv in tenths of a point (B=1000), all 48 P,V,M,F rows of benchmarks/noisy_disclosure.csv in integer points (B=100), and all sklearn Digits images. For Digits sum top four rows minus bottom four for each disjoint pair of columns, using columns 1 through 6 for triples or all eight for four (zero based, B=128). Labels are computed contrasts, not digit identities. Report coverage of the margin-one condition and the effect of breaking it. The aggregate magnitude can be supplied as a simulated free bound, not as an inferred margin. No ground-truth gap enters the executable policies.
4. All computational checks are descriptive. The experiments test proofs and implementation, not empirical generalization of a trained classifier. Include assumptions, failure examples, source paths, seeds, a standalone manuscript and replay instructions. Record changes in the final README.
