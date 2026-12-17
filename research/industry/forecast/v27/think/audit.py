"""Post-score inspection of the largest contributor in each panel. Never changes targets or estimates."""

import argparse
import json
from datetime import date
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path

from research_app.sec_quarters import Quarter, Snapshot

from ..budget.data import cutoff
from ..holdout.prepare import persist
from ..lock import active, digest, fmt, old
from .data import HERE, PANELS, folder, load, window
from .freeze import PRIMARY

TAGS = {
    "EarningsPerShareDiluted": "USD/shares",
    "IncomeLossFromContinuingOperationsPerDilutedShare": "USD/shares",
    "DiscontinuedOperationIncomeLossFromDiscontinuedOperationNetOfTaxPerDilutedShare": "USD/shares",
    "GoodwillImpairmentLoss": "USD",
}


def extract(raw, quarter):
    """Keep only unique single-quarter values from this filing, without imputing absent tags."""
    records = {}
    for tag, unit in TAGS.items():
        facts = raw["facts"]["us-gaap"].get(tag, {}).get("units", {}).get(unit, [])
        observations = {
            (r["start"], fmt(D(r["val"])))
            for r in facts
            if r.get("accn") == quarter.accession
            and r.get("end") == quarter.end.isoformat()
            and r.get("filed") == quarter.filed.isoformat()
            and r.get("start")
            and 75 <= (quarter.end - date.fromisoformat(r["start"])).days + 1 <= 110
        }
        if len(observations) == 1:
            start, value = observations.pop()
            records[tag] = dict(start=start, unit=unit, value=value)
    return records


def inspect(panel, cache):
    root = folder(panel)
    result = old.read(root / "results.json")
    comparison = result["trials"][PRIMARY]["comparisons"]["joint_minus_v278"]
    key = comparison["influence"]["issuer"]
    row = old.read(root / "outcomes.json")["cases"][key]
    snapshot = Snapshot.model_validate(load(panel)[key])
    content = (cache / (snapshot.cik + ".json")).read_bytes()
    if sha256(content).hexdigest() != row["raw_sha256"]:
        raise ValueError("Changed raw filing")
    raw = json.loads(content, parse_float=str)
    _, _, base, _ = active.context(snapshot.quarters, cutoff(window(panel)), None)
    target = Quarter.model_validate(row["quarter"])
    forecasts = old.read(root / "forecasts.json")
    if digest(forecasts) != result["forecast"]:
        raise ValueError("Forecast changed")
    modes = forecasts["trials"][PRIMARY]["methods"]
    estimates = {arm: forecasts["cases"][key]["eps"][code] for arm, code in modes.items()}

    def record(q):
        return dict(
            source=snapshot.source(q)["source"],
            accession=q.accession,
            end=q.end.isoformat(),
            filed=q.filed.isoformat(),
            eps=fmt(q.eps),
            net_per_share=fmt(q.net / q.shares),
            facts=extract(raw, q),
        )

    return dict(
        issuer=key,
        raw_sha256=row["raw_sha256"],
        source_score=digest(result),
        estimates=estimates,
        comparison=comparison["influence"],
        base=record(base),
        target=record(target),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_cache", type=Path)
    parser.add_argument("previous_cache", type=Path)
    args = parser.parse_args()
    rows = {p: inspect(p, args.previous_cache if p == "followup" else args.new_cache) for p in PANELS}
    persist(HERE / "audit.json", dict(status="post_hoc", fingerprint=digest(rows), cases=rows))
