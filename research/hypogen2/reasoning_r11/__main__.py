"""Plan an experiment, inspect source drift, or reproduce the evaluation."""

import argparse
import json
from pathlib import Path

from research_app.contrast_review import review
from research_app.experiment_session import step
from research_app.source_shift import monitor


def demo():
    case = {
        "deploy": ["0000", "1100"],
        "settings": ["00000", "01000", "11000", "00001", "10001", "11001"],
        "seen": [["00001", "11001", -5, 1]],
    }
    start = step(case)
    first = [[start["next"]["test"], 2]]
    second = first + [[step(case, first)["next"]["test"], 3]]
    return {"case": case, "readings": second, "result": step(case, second)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_subparsers(dest="mode", required=True)
    for name in ("run", "sources", "verify"):
        modes.add_parser(name).add_argument("path", type=Path)
    for name in ("demo", "repeat"):
        modes.add_parser(name)
    args = cli.parse_args()
    if args.mode == "demo":
        result = demo()
    elif args.mode == "verify":
        from .diagnostics import audit
        from .pipeline import run

        result = {"main": run(args.path), "post_hoc": audit(args.path)}
    elif args.mode == "repeat":
        from .policies import repeat

        result = repeat()
    else:
        data = json.loads(args.path.read_bytes())
        case = data.get("case", data)
        if args.mode == "sources":
            result = monitor(case["closed"], case["reports"])
        else:
            result = step(case, data.get("readings", []))
            if "claim" in data:
                rows = list(case["seen"])
                for k, y in data.get("readings", []):
                    a, b, c = result["menu"][k - 1]
                    rows.append([a, b, y, c])
                result["review"] = review(
                    rows,
                    case["deploy"],
                    data["claim"]["status"],
                    data["claim"]["points"],
                )
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
