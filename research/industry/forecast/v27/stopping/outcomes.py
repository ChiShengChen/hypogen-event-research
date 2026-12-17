"""Re-open the original SEC Company Facts snapshots only after both forecast files are published."""

import argparse
from pathlib import Path

from ..budget import outcomes
from ..holdout.prepare import persist
from .data import HERE, PANELS, load
from .freeze import frozen


def validate(panel, forecast, labels):
    return outcomes.validate(panel, forecast, labels, root=HERE, read_inputs=load)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    _, forecasts = frozen(args.panel)
    labels = outcomes.recover(args.panel, args.cache, forecasts, root=HERE, read_inputs=load)
    actual = validate(args.panel, forecasts, labels)
    persist(HERE / args.panel / "outcomes.json", labels)
    print(args.panel, len(actual), "matched")
