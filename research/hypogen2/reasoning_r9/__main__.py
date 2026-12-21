"""Offline hidden-mechanism study. Test numbers for 'run' start at 1."""

import argparse
import json
from pathlib import Path

from research.hypogen2.reasoning_r2.sources import read
from research_app.mechanism_distribution import (
    filing_forecast,
    infer,
    plan_query,
    reconcile,
)

from .evaluation import grid
from .worlds import make


def solve(b, test=None, reading=None):
    if (test is None) != (reading is None):
        raise ValueError("supply both --test and --reading")
    plan = plan_query(b)
    return {
        "test": plan["pick"] + 1,
        "gain": plan["gain"],
        "source_review": reconcile(b["reports"])[1],
        "inference": infer(b, None if test is None else (test - 1, reading)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=("demo", "stress", "channel", "run", "filing", "design", "verify"),
    )
    parser.add_argument("source", nargs="?", type=Path)
    parser.add_argument("--test", type=int)
    parser.add_argument("--reading", type=int)
    a = parser.parse_args()
    if a.command in ("run", "channel", "verify", "filing") and not a.source:
        parser.error("input path required")
    if a.command != "run" and (a.test is not None or a.reading is not None):
        parser.error("measurement requires run")
    if a.command == "demo":
        public, hidden = make(915)
        k = next(k for k, h in hidden.items() if h["regime"] == "noisy")
        b = public[k]
        plan = solve(b)
        j = plan["test"]
        y = hidden[k]["replies"][j - 1]
        result = {
            "problem": b,
            "before": plan,
            "observation": [j, y],
            "after": solve(b, j, y),
        }
    elif a.command == "stress":
        from .stress import run as stress

        result = stress()
    elif a.command == "design":
        result = grid(range(9000, 9100))
    elif a.command == "verify":
        from .pipeline import full

        result = full(a.source)
    elif a.command == "channel":
        from research_app.channel_inference import worksheet

        from .stress import predict as reference

        b = read(a.source)
        prob, point, delta = reference(b)
        result = {
            **worksheet(b),
            "growth_probability_pct": prob,
            "median": point,
            "flat_effect": delta,
        }
    elif a.command == "filing":
        c = read(a.source)
        result = filing_forecast(c["history"], c.get("quotes", []))
    else:
        result = solve(read(a.source), a.test, a.reading)
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
