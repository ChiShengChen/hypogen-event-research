"""CLI for offline case research, design checks and full R8 reproduction."""

import argparse
import json
from pathlib import Path

from research_app.cross_source import review
from research_app.mechanism_study import research
from research_app.mechanism_tests import rivals

from .archive import END, read
from .evaluation import experiment
from .pipeline import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("demo", "run", "check", "design", "verify"))
    parser.add_argument("source", nargs="?", type=Path)
    parser.add_argument("--fixed", action="store_true")
    a = parser.parse_args()
    if a.command in ("run", "check", "verify") and not a.source:
        parser.error("missing input path")
    if a.command == "demo":
        v = rivals(
            {"R": 100, "C": 60, "E": 28, "O": 12}, {"R": 120, "C": 72, "E": 30, "O": 18}
        )
    elif a.command == "verify":
        v = run(a.source)
    elif a.command == "check":
        v = review(read(a.source))
    elif a.command == "design":
        v = experiment()
    else:
        data = read(a.source)
        v = research(
            data["issuer"],
            data["comparators"],
            cutoff=data.get("cutoff", END),
            mode="fixed" if a.fixed else "active",
        )
    print(json.dumps(v, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
