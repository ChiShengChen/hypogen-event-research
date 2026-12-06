# Discovery Benchmark v1 — six-case development pilot

Hypogen failed the frozen pilot gate against all three controls. Direct Astra reached the Q ceiling in both reviews. The Hypogen arm is the single-pass structured prompt defined in this PR.

## Mean scores

| Arm | Q /12 | D /8 | Alignment /2 | Distinct mechanisms /3 | Delivered | Major errors |
|---|---:|---:|---:|---:|---:|---:|
| direct | 12.00 | 7.75 | 2.00 | 3.00 | 6/6 | 0 |
| reflection | 11.92 | 7.08 | 2.00 | 3.00 | 6/6 | 0 |
| diverse | 11.92 | 7.67 | 2.00 | 3.00 | 6/6 | 0 |
| hypogen | 11.33 | 7.75 | 2.00 | 2.67 | 6/6 | 0 |

Each average weights the six cases and two reviewers equally. The mechanism count is descriptive. Six independent cases, one complete sample per arm; 12 paired ratings do not make 12 independent cases. The two Mars experiments share a mission platform.

## Paired differences, Hypogen minus control

| Control | Review | ΔQ | ΔD | Guards | Gate |
|---|---:|---:|---:|---|---|
| direct | 1 | -5/6 | 1/6 | False | False |
| direct | 2 | -1/2 | -1/6 | True | False |
| reflection | 1 | -2/3 | 2/3 | True | False |
| reflection | 2 | -1/2 | 2/3 | True | False |
| diverse | 1 | -2/3 | 1/6 | False | False |
| diverse | 2 | -1/2 | 0 | True | False |

Both reviewers counted only two distinct Hypogen mechanisms for Ingenuity and Webb. The first compared general retained flight margin with more specific constraints; the second offered competing signs of the same focal-surface match. Direct Astra scored all six sets at the Q ceiling, making a +0.5 gain against it impossible in this pilot. The protocol and thresholds were retained.

## Point-in-time evidence and scope

- DV01 · 2022-10-11 · An impact changed the measured orbital period of Dimorphos. [Issuer source](https://www.nasa.gov/news-release/nasa-confirms-dart-mission-impact-changed-asteroids-motion-in-space/)
- DV02 · 2023-09-06 · A Mars oxygen-production demonstration has completed its runs. [Issuer source](https://science.nasa.gov/resource/the-sound-of-moxie-at-work-on-mars/)
- DV03 · 2021-04-19 · A Mars helicopter completed its first powered controlled flight. [Issuer source](https://www.jpl.nasa.gov/images/pia24521-perseverances-mastcam-z-video-of-ingenuitys-first-full-flight/)
- DV04 · 2023-11-16 · Deep-space optical communications achieved first light. [Issuer source](https://www.nasa.gov/missions/psyche-mission/nasas-deep-space-optical-comm-demo-sends-receives-first-data/)
- DV05 · 2024-01-19 · Curators opened the OSIRIS-REx sampler head. [Issuer source](https://www.nasa.gov/image-article/nasas-osiris-rex-curation-team-reveals-remaining-asteroid-sample/)
- DV06 · 2022-04-01 · Webb completed a stage of multi-instrument optical alignment. [Issuer source](https://science.nasa.gov/blogs/webb/2022/04/01/webb-completes-first-multi-instrument-alignment/)

The cohort was selected purposively from NASA/JPL mission milestones. Prior repository experiment text was screened for the six event names; model pretraining exposure is unknown. All prompts received identical curated summaries, goals and 90-day horizons. NASA/JPL extracts were retrieved later than the cutoff and cannot establish the historical web-page bytes. The independent source review found the summaries consistent with the displayed publication dates. DART’s source discussed recoil from ejecta beyond the supplied summary. Novelty is relative to the supplied packet.

## Execution and replay

Dataset SHA-256: `ca685a7a3cbbf71cecc18c10fa89eb7d549a9579097598d44e64baa1bbca33c2`. The canonical dataset, four prompts, limits, source receipts, exposure protocol, two mapping hashes and scorer digest were sealed before generation. Four isolated Work generation sessions, two independent masked reviews and one source/rubric review used requested model gpt-6.2-astra. One draw per arm; no semantic retries, no outside research by generators, no external paid API use. Each output contains 18 hypotheses and six questions. Visible JSON bytes were checked against the common 8,500-byte cap. Provider-side token limits, actual reasoning expenditure, model snapshot and latency are not available. Scores reflect matched requested budgets and a verified visible-output ceiling.

Run `python -m benchmarks.discovery_runner report dataset.json ratings.json` from the project checkout against the replay files. The original score command supplies the frozen gate; report adds axis and mechanism totals. The full replay includes the original questions, all raw outputs, anonymized packets, maps, reviewer rationales, source excerpts and per-stage receipts. No production promotion or formal superiority claim.

Replay archive: Discovery_Benchmark_v1_replay.zip (30 files plus manifest). SHA-256 a906c34a6fc9bd6409841c23e98072a7fb8487cc086acdf43c898a7121555f84. The archive includes both raw blind ballots and dispatched answer packets. Source audit receipts are local orchestration records; provider IDs and private reasoning are unavailable.
