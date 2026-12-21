"""Reconstruct causal summaries, test constant effects and audit source dependence."""

import argparse
import json
from pathlib import Path

from research.hypogen2.reasoning_r2.sources import read
from research_app.mechanism_revision import investigate
from research_app.source_dependence import audit

from .worlds import make


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "command",
        choices=("demo", "audit", "run", "sources", "design", "verify", "stress"),
    )
    cli.add_argument("path", nargs="?", type=Path)
    cli.add_argument("--noise", type=float, default=1.0)
    a = cli.parse_args()
    if not a.path and a.command in ("verify", "audit", "run", "sources"):
        cli.error("supply a JSON path or archive directory")
    if a.command == "verify":
        from .pipeline import consistency_check, run
        from .removal import run as ablate_field

        out = {
            "primary": run(a.path),
            "removal": ablate_field(a.path),
            "consistency": consistency_check(a.path),
        }
    elif a.command == "audit":
        from research_app.mechanism_revision import consistency

        out = consistency(**read(a.path))
    elif a.command == "design":
        from .evaluation import ablate

        out = ablate(range(10000, 10050))
    elif a.command == "stress":
        from .stress import robustness

        out = robustness()
    elif a.command == "sources":
        x = read(a.path)
        out = audit(x["closed"], x["reports"])
    else:
        if a.command == "demo":
            public, trials, _ = make(2027)
            x = {**public["U01"], "trials": trials["U01"]}
        else:
            x = read(a.path)
        out = {"input": x, "result": investigate(x, x["trials"], a.noise)}
    print(json.dumps(out, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
