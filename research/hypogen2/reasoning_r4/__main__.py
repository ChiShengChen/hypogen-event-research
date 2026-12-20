"""Generate a menu offline or reproduce the locked research experiment."""

import argparse
import json
from pathlib import Path

from research_app.hypothesis_generation import generate


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    demo = sub.add_parser("generate")
    demo.add_argument(
        "--brief", action="store_true", help="show hypotheses and checks in Chinese"
    )
    demo.add_argument(
        "input", type=Path, nargs="?", default=Path(__file__).with_name("example.json")
    )
    demo.add_argument("--year", type=int, default=2026)
    demo.add_argument("--quarter", choices=(2, 3), type=int, default=2)
    for name in (
        "prepare",
        "seal2",
        "open2",
        "seal3",
        "open3",
        "score",
        "verify",
        "verify-raw",
    ):
        sub.add_parser(name).add_argument("root", type=Path)
    args = parser.parse_args()
    if args.action == "generate":
        model = json.loads(Path(__file__).with_name("model.json").read_bytes())
        result = generate(
            model, json.loads(args.input.read_bytes()), args.year, args.quarter
        )
        if args.brief:
            from .brief import brief

            print(brief(result))
            return
        print(json.dumps(result, indent=2, allow_nan=False))
    else:
        from .pipeline import run

        print(run(args.root, args.action))


if __name__ == "__main__":
    main()
