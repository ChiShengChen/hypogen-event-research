"""Replay the original six V21 cases. Never infer missing product quantities from total EPS."""

from copy import deepcopy
from pathlib import Path
import json

from research.adaptive_generation.v21.panels import build
from research.adaptive_generation.v21.pipeline import base
from research_app import active_forecast as v, enrichment


def audit():
    results = {}
    for key, arms in build().items():
        original, _, _ = base(key, "v20")
        report = deepcopy(original)
        report["v21"] = deepcopy(arms["v20_plus"]["audit"])
        enrichment.refresh(report)
        frozen = deepcopy(report)
        checks = {c["card_id"]: c for c in v.plan(report)["checks"]}
        results[key] = [checks[r["card_id"]] for r in report["v21"]["items"]]
        assert report == frozen
        assert report["auto_questions"] == original["auto_questions"]
        assert all(x["status"] == "needs_evidence" for x in results[key])
    assert sum(map(len, results.values())) == 11
    return results


if __name__ == "__main__":
    Path(__file__).with_name("questions.json").write_text(
        json.dumps(audit(), ensure_ascii=False, indent=2) + "\n"
    )
