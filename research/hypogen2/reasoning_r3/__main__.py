"""Run the public example or replay a private research archive."""

import argparse
import json
from pathlib import Path

from research_app.dual_objective import predict


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    example = sub.add_parser("predict")
    example.add_argument(
        "file", type=Path, nargs="?", default=Path(__file__).with_name("example.json")
    )
    example.add_argument("--year", type=int, default=2026)
    example.add_argument("--quarter", type=int, choices=(2, 3), default=2)
    example.add_argument(
        "--objective", choices=("hit", "error", "both"), default="both"
    )
    for action in (
        "prepare",
        "seal2",
        "open2",
        "seal3",
        "open3",
        "score",
        "verify",
        "verify-raw",
    ):
        sub.add_parser(action).add_argument("root", type=Path)
    args = parser.parse_args()
    if args.action == "predict":
        model = json.loads(Path(__file__).with_name("model.json").read_bytes())
        result = predict(
            model,
            json.loads(args.file.read_bytes()),
            args.year,
            args.quarter,
            objective=args.objective,
        )
        print(json.dumps(result, indent=2, allow_nan=False))
    else:
        from .pipeline import run

        print(run(args.root, args.action))


if __name__ == "__main__":
    main()
