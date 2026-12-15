"""Opt-in V20 comparison on the production Codex adapter. Makes real model calls."""
import argparse
import json
import os
from pathlib import Path
from unittest.mock import patch

from research_app.adapters import ScenarioCodex, with_generation
from research_app.research import build_report
from research_app.schema import Event
from .run import FILES, PROFILES


def run(event, name, model):
    settings = dict(RESEARCH_TOKEN_EFFICIENCY=name, RESEARCH_CODEX_MODEL=model,
                    RESEARCH_TOKEN_CACHE_DISCOUNT="0", RESEARCH_TOKEN_OMISSION_CHARS="32",
                    RESEARCH_TOKEN_VALUE_CHARS="160", RESEARCH_TOKEN_EXTRA_BUDGET="128",
                    RESEARCH_TOKEN_COST_PER_100="0.1")
    with patch.dict(os.environ, settings):
        engine = with_generation(ScenarioCodex(), "v20")
        engine.token_receipts = []
        report = build_report(event, engine)
    audit = report["competition"]
    receipts = engine.token_receipts
    expected = audit["calls"] + 1
    complete = len(receipts) == expected and not audit["errors"]
    totals = {}
    for field in ("input_tokens", "cached_input_tokens", "output_tokens"):
        counts = [r[field] for r in receipts]
        totals[field] = sum(counts) if complete and None not in counts else None
    return dict(adapter=engine.identity, receipts=receipts, totals=totals, audit=audit,
                final=report["stance_cases"], questions=report["auto_questions"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--case", choices=[f.stem for f in FILES], default="asml-earnings")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    event = Event.model_validate_json(next(f for f in FILES if f.stem == args.case).read_bytes())
    args.out.mkdir(parents=True, exist_ok=False)
    for name in PROFILES:
        result = run(event, name, args.model)
        (args.out / f"{name}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        print(name, result["totals"], result["audit"]["accepted"])
