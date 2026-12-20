"""Post-hoc audit on the previous R4 panel. Never pool with the new cohort."""

import argparse
from pathlib import Path

from research.hypogen2.reasoning_r2.sources import digest, encode, extract, read
from research.hypogen2.reasoning_r3 import sources
from research.hypogen2.reasoning_r3.pipeline import require_same
from research_app.research_selection import select

from .evidence import facts, lookup
from .pipeline import GENERATOR, HERE
from .score import measure, summarize

MENUS = {
    2: "9e850a962391245175d52c5509a2510333a75676d1d9e1b8a8e6a71364a5011a",
    3: "fe4bc7c27340bd18b54554de6369c08fb92f91504981dc52ab65b569d531d683",
}
OUTCOMES = {
    2: "185cea556064cc38c20b302fe99dc6ccac0df1789057fed70b57f572824a0cef",
    3: "b205559d47a2f49066b51c21ca4bbff96177baba46f3e393f328b7f88ecab486",
}


def run(root):
    m = read(HERE / "model.json")
    generator = read(GENERATOR)
    menus = {q: {} for q in MENUS}
    targets = {q: {} for q in MENUS}
    metrics = {q: [] for q in MENUS}
    for meta in read(root / "r4audit.json"):
        if meta["status"] != "eligible":
            continue
        c = meta["cik"]
        raw = sources.capture(root, c)
        if digest(raw) != meta["sha256"]:
            raise ValueError("changed R4 raw file")
        periods = extract(raw, c, until="2026-12-15")
        for q in MENUS:
            y = sources.truth(periods, 2026, q)
            targets[q][c] = periods[f"2026Q{q}"] if y else None
            h = sources.history(periods, 2026, q)

            def ask(field, rows=periods, quarter=q, filing=raw):
                return lookup(facts(filing), rows, 2026, quarter, field)

            r = select(m, generator, h, 2026, q, lookup=ask) if h else None
            menus[q][c] = r["menu"] if r else None
            choices = (
                [None] * 5
                if not r
                else [
                    r["menu"]["picks"]["hit"],
                    r["menu"]["picks"]["error"],
                    r["decision"]["hit"],
                    r["decision"]["error"],
                    r["selected"],
                ]
            )
            metrics[q].append([measure(r, y, n) for n in choices])
    report = {}
    for q, expected in MENUS.items():
        if (
            digest(encode(menus[q])) != expected
            or digest(encode(targets[q])) != OUTCOMES[q]
        ):
            raise ValueError(
                "does not reproduce the archived R4 candidate or target files"
            )
        report[f"q{q}"] = {
            "menu_digest": expected,
            "target_digest": OUTCOMES[q],
            "metrics": {
                k: summarize([r[i] for r in metrics[q]])
                for i, k in enumerate(("r4_hit", "r4_error", "hit", "static", "active"))
            },
        }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    require_same(run(args.root), HERE / "legacy.json")
    print("Both archived panels match")
