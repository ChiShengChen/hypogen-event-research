# Offline runner checkpoint

The runner prepares four matched request packets and scores externally supplied ratings. It does not invoke a model, verify external receipts, enforce provider token budgets, or implement blind mapping. The Hypogen arm is a prompt-only prototype, not graph search or the production pipeline. Do not call this a full Hypogen comparison.

Prepare: python -m benchmarks.discovery_runner prepare dataset.json limits.json private_packets

Score: python -m benchmarks.discovery_runner score dataset.json ratings.json

Dataset must contain six unique development cases with id, event, goal, cutoff, horizon, evidence. Limits must contain requested_model and max_output_tokens. Before live execution independently verify source provenance, exposure, freeze raw dataset and all packets, enforce matched resource budgets, record actual worker starts and receipts, and create two independent blinded review packets. Keep raw material private. The first live external run is recorded in [the pilot report](v1-pilot-report.md). For joined ratings with mechanism counts, run `python -m benchmarks.discovery_runner report dataset.json ratings.json`. Existing acceptance remains unchanged.
