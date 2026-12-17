"""Verify every input from original bytes and link a unique subsequent quarter to each frozen case."""

import argparse
from pathlib import Path

from ..budget import outcomes
from ..holdout.prepare import persist
from .data import PANELS, folder, load, root, window
from .freeze import frozen


def context(panel):
    return dict(root=root(panel), read_inputs=lambda _: load(panel))


def validate(panel, forecast, labels):
    return outcomes.validate(window(panel), forecast, labels, **context(panel))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    _, forecast = frozen(args.panel)
    labels = outcomes.recover(window(args.panel), args.cache, forecast, **context(args.panel))
    actual = validate(args.panel, forecast, labels)
    persist(folder(args.panel) / "outcomes.json", labels)
    print(args.panel, len(actual), "matched")
