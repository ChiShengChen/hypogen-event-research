"""Match the first subsequent diluted EPS after both new V33 blocks are sealed."""

import argparse
from pathlib import Path

from ..v27.lock import digest, old
from ..v30.outcomes import validate_rows
from ..v31.outcomes import recover_blocks
from .data import BLOCKS, HERE, inputs, screen_log
from .freeze import frozen


def actual(panel, lock):
    labels = old.read(HERE / panel / "outcomes.json")
    return validate_rows(inputs(panel), lock, labels), digest(labels)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    recover_blocks(args.cache, args.workers, BLOCKS, HERE, frozen, screen_log, inputs)
