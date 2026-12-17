"""Post-hoc split of actual harms, foregone gains and strict overshoots. No new forecasts."""

import argparse
from collections import defaultdict
from decimal import Decimal as D
from random import Random

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, fmt, old
from .data import BLOCKS, DEV, HERE
from .score import records


def divergence(r):
    left, right = r["paths"]["v30"], r["paths"]["v31"]
    if left == right:
        return "same"
    if not right:
        return "stop_first"
    if left and left[0] == right[0] and len(right) < len(left):
        return "stop_second"
    return "other_path"


def harm(r, arm):
    delta = r["loss"][arm] - r["loss"]["free"]
    overshoot = (r["eps"][arm] - r["actual"]) * (r["eps"]["free"] - r["actual"]) < 0 and delta > 0
    return max(delta, D(0)), max(-delta, D(0)), overshoot


def tradeoff(valid, arm):
    harm_values, gains, crossed = zip(*(harm(r, arm) for r in valid))
    return dict(
        added=fmt(sum(harm_values)),
        saved=fmt(sum(gains)),
        overshoots=sum(crossed),
        overshoot_harm=fmt(sum(h for h, b in zip(harm_values, crossed) if b)),
    )


def breakdown(rows):
    by_path = defaultdict(list)
    for row in rows:
        by_path[divergence(row)].append(row)
    out = {}
    for name, subset in by_path.items():
        changes = [(r["key"], r["loss"]["v31"] - r["loss"]["v30"]) for r in subset if "loss" in r]
        out[name] = dict(
            eligible=len(subset),
            matched=len(changes),
            better=sum(d < 0 for _, d in changes),
            worse=sum(d > 0 for _, d in changes),
            avoided=fmt(sum((-d for _, d in changes if d < 0), D(0))),
            missed=fmt(sum((d for _, d in changes if d > 0), D(0))),
        )
    return out


def matched_interval(rows):
    """Recompute the expected-read mixture within each issuer bootstrap sample."""
    groups = defaultdict(lambda: [0, 0, 0, D(0), D(0)])
    for r in rows:
        g = groups[r["cik"]]
        for i, a in enumerate(("v30", "v31")):
            g[i] += r["asks"][a]
            if "loss" in r:
                g[3 + i] += r["loss"][a] - r["loss"]["free"]
        g[2] += int("loss" in r)
    values = []
    rng = Random(31)
    clusters = [(a, b, n, float(x), float(y)) for a, b, n, x, y in groups.values()]
    for _ in range(10000):
        a, b, n, x, y = map(sum, zip(*rng.choices(clusters, k=len(clusters))))
        if n:
            low = min(a, b)
            values.append(((y * low / b if b else 0) - (x * low / a if a else 0)) / n)
    values.sort()
    return [round(values[(p * len(values) - 1) // 1000], 8) for p in (25, 975)]


def analyze(rows):
    valid = [r for r in rows if "loss" in r]
    ordered = sorted(valid, key=lambda r: r["loss"]["v31"] - r["loss"]["v30"])
    return dict(
        by_path=breakdown(rows),
        vs_free={a: tradeoff(valid, a) for a in ("v30", "higher", "veto", "v31")},
        equal_expected_reads_ci95=matched_interval(rows),
        best=ordered[0]["key"],
        worst=ordered[-1]["key"],
    )


def report():
    summary = old.read(HERE / "summary.json")
    checked(summary)
    cases = {}
    for study, blocks in (("primary", BLOCKS), ("development", DEV)):
        rows = []
        for p in blocks:
            panel, sources = records(p)
            if sources != summary["sources"][p]:
                raise ValueError("Source mismatch")
            rows.extend(panel)
        cases[study] = analyze(rows)
    return dict(study=digest(summary), fingerprint=digest(cases), cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    path = HERE / "diagnostics.json"
    args = parser.parse_args()
    result = report()
    if args.write:
        persist(path, result)
    if old.read(path) != result:
        raise ValueError("Changed diagnostic")
    print(result["cases"]["primary"])
