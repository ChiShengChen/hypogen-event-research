# Can Hypogen's automatic collection run, and what does it collect?

Checked 2026-12-22 on `main` (`50a3f1e`). Offline results: `feasibility.json`, produced by `feasibility.py`.

## What exists

| Path | What it does | Needs |
|---|---|---|
| `supply_search.enrich` (production, V20) | One targeted search, only if a keyword trigger finds a gap | Codex CLI with web search |
| `discovery.collect` (older, opt-in) | Three rounds: issuer release, follow-up, supply chain. A fourth with `industry=True` | Codex CLI with web search |
| `filing_discovery` | One issuer's earnings 8-K and exhibit | Direct access to SEC, `SEC_USER_AGENT` |
| `auto_intake` | Reads one given URL or PDF | Direct access to a short host list |

All searches are limited to listed official domains (default `sec.gov`). No module searches news, and no code refers to a "kg2" source. What the original request described, finding news, knowledge-graph links and filings by itself, is only partly built.

## Findings

1. **The production trigger almost never fires.** On the 72 real events of six pilots it asks for a search 0 times on the headline alone and 4 times when the available excerpt or figures are added. Full release texts were not stored, so the rate on them is unknown. The keyword list also misses plain English such as "halted production" and "shipments suspended".
2. **The three-round collector returns nothing when the cutoff is the present.** A source counts as obtained when the search returns, which is after a cutoff set at input time, so every source is dropped as `after_cutoff`. With a cutoff later than the collection it works. The production path avoids this through `live_now`. Not changed here.
3. **It cannot run as it is in this container.** The Codex CLI is absent and its quota is used up. The container's network blocks SEC, news sites, FinMind and the newswires.
4. **It can be run through another model.** `discovery.collect` accepts any object with a `search` method. A stand-in confirmed that its domain, date and seen-URL gates still apply.

## Way to run it

Agents with web search and fetch tools carry out the collector's own prompts. Their results go through `discovery.collect`, gates included. Two differences from Codex remain: another model does the searching, and the list of URLs seen is reported by the agent and not logged by the tool.
