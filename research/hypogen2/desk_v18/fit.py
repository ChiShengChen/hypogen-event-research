"""Fit bounded, origin-month fixed-effect ridge models without a runtime dependency."""

import json
from collections import defaultdict
from math import fsum, log
from statistics import fmean

from research_app.desk.repricing import capped, features


def ridge(rows):
    # Each row contains three predictors and the response. SPD with lambda 10.
    by_month = defaultdict(list)
    for month, row in rows:
        by_month[month].append(row)
    if not by_month:
        raise ValueError("empty training sample")
    centered = []
    for month in sorted(by_month):
        obs = by_month[month]
        mu = list(map(fmean, zip(*obs, strict=True)))
        centered.extend([[a - b for a, b in zip(r, mu, strict=True)] for r in obs])
    aug = [
        [fsum(r[i] * r[j] for r in centered) + 10 * (i == j) for j in range(4)]
        for i in range(3)
    ]
    for i in range(3):
        aug[i] = [v / aug[i][i] for v in aug[i]]
        for j in range(3):
            if i != j:
                aug[j] = [
                    v - aug[j][i] * u for v, u in zip(aug[j], aug[i], strict=True)
                ]
    return tuple(r[3] for r in aug)


def train(data):
    samples = {k: [] for k in ("direct", "growth", "rerate")}
    seen = set()
    for year in (2022, 2023):
        archive = json.loads((data / f"revisions32-{year}.json").read_bytes())
        for row in archive["rows"]:
            r = dict(zip(archive["columns"], row, strict=True))
            m = r["month"]
            if not "2022-03" <= m <= "2023-03":
                continue
            key = (r["code"], m)
            if key in seen:
                raise ValueError("duplicate fit origin")
            seen.add(key)
            start, spot = r["spot"], r["spotPE"]
            trailing = start / spot
            x = features(r["eps"], trailing, spot, start / r["threshold"])
            end, y = r["actual"], r["realized"]
            samples["direct"].append((m, (*x, capped(log(end / start)))))
            if y is not None and y > 0:
                samples["growth"].append((m, (*x, capped(log(y / trailing)))))
                samples["rerate"].append((m, (*x, capped(log(end / y / spot)))))
    weights = {k: ridge(v) for k, v in samples.items()}
    return weights, {
        "n": {k: len(v) for k, v in samples.items()},
        "months": sorted({m for _, m in seen}),
        "issuers": len({c for c, _ in seen}),
    }


def module(weights):
    return (
        '"""Frozen by research.hypogen2.desk_v18.replay. Last training origin 2023-03."""\n\n'
        + "WEIGHTS = {\n"
        + "".join(f'    "{k}": {v!r},\n' for k, v in weights.items())
        + "}\n"
    )
