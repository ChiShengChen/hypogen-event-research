# Evidence replay protocol

Freeze this design before computing paired errors. This is a historical, previously explored panel. The V2 repository contains outcomes, and source inspection preceded this design. This is neither preregistration nor a blind or prospective trial.

## Population and clock

Use the complete Analyst V2 panel at ed94fe9, two monthly readings, daily cutoff on the 20th of the third month. Use every company-quarter in panel.targets(), including its four original examples and the older DRAM cycle. Keep missing filings and identical predictions in denominators. No model calls, fresh trade decisions, record changes or feedback from the forward register. The host builds validated truncated packets from existing tables. The forecaster receives those packets and documents only. Freeze predictions on disk, then load target EPS, gross profit and revenue in a separate scoring step.

## Two comparisons

1. As shipped. A runs unchanged Core on each packet. B runs #196 without search. C runs #196 with one follow-up and one document maximum, two lookup units. Documents collected now retain actual retrieval dates. Never substitute publication dates. Existing packet guides are inputs to all three. This panel has no submitted single-value claims, so B measures compatibility, not detection power.
2. Research-only publication-date replay. A is identical. B also reads the linked previous-quarter report when available. C starts from B, requests one alternate official report wherever the target margin band is still absent and stops on missing or unsupported content. Count an empty index lookup. The alternate index contains SEC releases for the two US filers and the corresponding conference slides if a release rather than slides was linked. Do not re-read the same document or replace a pre-existing guide. Only two explicit layouts are supported, an issuer-bound SEC expectations paragraph and a dated investor-conference outlook slide. Keep both ends of both rate bands. Use the existing Core midpoint policy, hold sales and share basis fixed. Also run C with gross margin only, preserving original inputs. Do not treat a midpoint as a quoted point. This replay assumes the current copy reflects the original publication. It does not meet the strict acquisition clock and must not enter live evidence or stored forecasts.

## Analysis

Report paired EPS MAE in TWD per share, gross-margin MAE in points, EPS sign errors and corrections, wins, losses, ties, touched rows, issuer and time splits and leave-one-issuer-out deltas. Use per-issuer resampling (10,000 replicates, fixed seed) as a sensitivity analysis, not inference about other firms. Report conditional and full denominators. A document read and an index lookup each cost one unit, excluding the common historical model and corpus construction. Never translate these units into money or token spend. Measure the cost of unsuccessful attempts too. Include an audit of deliberate errors on real documents separately from the unmodified panel. No tuning or switch of production defaults from this test.
