"""One generated question per archived event for offline architecture diagnostics."""

import json
from pathlib import Path
from zipfile import ZipFile

from research.quality_cost_v1.design import ISSUERS
from research_app.forecast_translation import question_card

ROOT = Path(__file__).resolve().parents[2]
ARCHIVES = {
    "research/industry/selection/raw/a1.json": ("D04", "D06", "D10", "D12"),
    "research/industry/selection/raw/a2.json": ("D01", "D05", "D07", "D11"),
    "research/industry/selection/raw/a3.json": ("S1", "S2", "S3", "S4"),
    "research/adaptive_generation/v20/trial/raw/t5.json": ("H1", "H2", "H3", "H4"),
    "research/adaptive_generation/v21/raw/g1.json": ("D02",),
    "research/adaptive_generation/v21/raw/g2.json": ("D08",),
}
# Deliberate examples of channel inventory, migration, reallocation and deferred delivery.
# For all other events take the first generated candidate, irrespective of its later rank.
PATHS = {"D10": 0, "S1": 1, "S2": 1, "S4": 2}
AIRLINES = "research/quality_cost_v1/study.zip"


def _row(key, source, batch):
    if key in PATHS:
        field, index, origin = "paths", PATHS[key], "supply"
    else:
        field, index, origin = "candidates", 0, "candidate"
    card = question_card(origin, batch[field][index])
    card["id"] = f"Q-{key}"
    return {"id": key, "source": f"{source}/{field}/{index}", "card": card}


def cases():
    """Read only archived inputs to the diagnostic, without model calls or scoring data."""
    rows = []
    for filename, keys in ARCHIVES.items():
        batches = json.loads((ROOT / filename).read_bytes())
        for key in keys:
            rows.append(_row(key, f"{filename}#/{key}", batches[key]))
    with ZipFile(ROOT / AIRLINES) as archive:
        for year in (2024, 2025):
            for issuer in ISSUERS:
                key = f"{year}-{issuer}"
                output = json.loads(archive.read(f"outputs/{key}-v6.json"))
                request = output["trace"][-1]
                member = f"calls/{request}.json"
                call = json.loads(archive.read(member))
                if (output["case"], output["arm"], call["stage"], call["request"]) != (
                    key,
                    "v6",
                    "SupplyBatch",
                    request,
                ):
                    raise ValueError(f"Unexpected archived call for {key}")
                rows.append(_row(key, f"{AIRLINES}!{member}#/answer", call["answer"]))
    return rows
