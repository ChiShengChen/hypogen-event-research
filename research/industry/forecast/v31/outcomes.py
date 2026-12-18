"""Recover dated targets from the exact cached bytes after both forecast seals."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from ..v27.holdout.prepare import persist
from ..v27.lock import digest, old
from ..v30 import outcomes as previous
from .data import BLOCKS, DEV, HERE, inputs, screen_log
from .freeze import frozen


def actual(panel, lock):
    if panel in DEV:
        p = previous.BLOCKS[DEV.index(panel)]
        labels = old.read(previous.HERE / p / "outcomes.json")
        return previous.validate(p, previous.frozen(p), labels), digest(labels)
    labels = old.read(HERE / panel / "outcomes.json")
    return previous.validate_rows(inputs(panel), lock, labels), digest(labels)


def recover_all(cache, workers):
    recover_blocks(cache, workers, BLOCKS, HERE, frozen, screen_log, inputs)


def recover_blocks(cache, workers, panels, directory, load_lock, load_screen, load_inputs):
    locks = {p: load_lock(p) for p in panels}
    screens = {p: load_screen(p) for p in panels}
    if screens[panels[0]].keys() & screens[panels[1]].keys():
        raise ValueError("Issuer overlap")
    for panel, lock in locks.items():
        books = load_inputs(panel)
        groups = defaultdict(dict)
        for k, item in books.items():
            groups[item["snapshot"]["cik"]][k] = item
        jobs = [(cache, cik, screens[panel][cik], group) for cik, group in groups.items()]
        with ProcessPoolExecutor(max_workers=workers) as pool:
            rows = {k: v for group in pool.map(previous.recover, jobs) for k, v in group.items()}
        labels = dict(forecast=digest(lock), fingerprint=digest(rows), cases=rows)
        matched = previous.validate_rows(books, lock, labels)
        persist(directory / panel / "outcomes.json", labels)
        print(panel, len(matched), "of", len(rows), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    recover_all(args.cache, args.workers)
