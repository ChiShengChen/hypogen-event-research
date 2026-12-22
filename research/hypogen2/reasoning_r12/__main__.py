"""Run a warehouse study, issue a proof, or check an exported certificate."""

import argparse
import json
from pathlib import Path

from research_app.experiment_partner import consult, evidence
from research_app.verified_contrasts import verify


def demo():
    x = {
        "deploy": ["0000", "1100"],
        "seen": [["00000", "01000", -4, 1], ["01001", "00001", 3, 1]],
        "menu": [["11000", "01000", 0], ["01001", "11001", 1], ["00000", "01000", 1]],
        "cuts": [0, 1, 2],
    }
    return {
        "case": x,
        "readings": [[1, -6], [2, 4]],
        "claim": {"status": ["N", "P", "P"], "points": [-10, 1]},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    for n in ("run", "check", "verify"):
        sub.add_parser(n).add_argument("path", type=Path)
    for n in ("repeat", "demo", "stress"):
        sub.add_parser(n)
    args = parser.parse_args()
    if args.mode == "verify":
        from .diagnostics import diagnostic
        from .pipeline import run

        result = {"primary": run(args.path), "post_hoc": diagnostic(args.path)}
    elif args.mode == "stress":
        from .stress import run

        result = run()
    elif args.mode == "repeat":
        from .policies import repeat

        result = repeat()
    else:
        data = demo() if args.mode == "demo" else json.loads(args.path.read_bytes())
        x = data["case"]
        r = data.get("readings", [])
        if args.mode == "check":
            result = {
                "valid": verify(
                    evidence(x, r)[0], x["deploy"], x["cuts"], data["proof"]
                )
            }
        else:
            result = {**data, **consult(x, r, data.get("proposal"), data.get("claim"))}
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
