"""Join the archived benchmark panel and fit two training-month fixed effects models."""

import json
from collections import defaultdict
from datetime import date
from math import isclose, isfinite
from statistics import fmean

from ..desk_v21 import fit

TRAIN = ("2022-03", "2023-03")
TEST = ("2024-06", "2025-11")


def month_index(value):
    d = date.fromisoformat(value + "-01")
    return d.year * 12 + d.month


def checked_targets(r, a, c):
    k = r["month"], r["code"]
    if any((z["month"], z["code"]) != k for z in (a, c)):
        raise ValueError("mismatched benchmark identity")
    if (
        month_index(k[0]) - month_index(c["vintage"]) < 2
        or not c["hasPeers"]
        or a["peers"] < 5
        or a["peers"] != c["peers"]
        or a["sector"] != c["sector"]
        or a["sector"] in ("未分類", "", None)
    ):
        raise ValueError("ineligible historical industry")
    m, p = a["marketReturn"], a["peerReturn"]
    if not all(isfinite(z) and z > 0 for z in (r["actual"], r["spot"], 1 + m, 1 + p)):
        raise ValueError("invalid price return")
    # The export loses the maturity peer count. Never silently score a market fallback.
    if m == p:
        raise ValueError("indistinguishable from peer fallback")
    raw = r["actual"] / r["spot"] - 1
    if not isclose(raw - p, a["excess"], rel_tol=0, abs_tol=1.1e-6):
        raise ValueError("inconsistent rounded benchmark")
    return raw - m, raw - p


def panel(folder, span):
    years = range(int(span[0][:4]), int(span[1][:4]) + 1)
    inputs = {}
    for r in fit.archive(folder, years):
        m = r["month"]
        if span[0] <= m <= span[1]:
            inputs[m, r["code"]] = r
    labels = {}
    for year in years:
        by_month = json.loads((folder / f"adaptive-market-{year}.json").read_bytes())
        file = json.loads((folder / f"adaptive36-{year}.json").read_bytes())
        if file["year"] != year or file["model"] != "StockLens-Hypogen-V36":
            raise ValueError("wrong benchmark release")
        for values in file["rows"]:
            a = dict(zip(file["columns"], values, strict=True))
            m, code = k = a["month"], a["code"]
            if not span[0] <= m <= span[1]:
                continue
            if k in labels or not m.startswith(str(year)):
                raise ValueError("duplicate or misplaced benchmark")
            labels[k] = a, by_month[m][code]
    if not inputs or inputs.keys() != labels.keys():
        raise ValueError("unpaired issuer-month")
    return inputs, labels


def coefficients(rows):
    groups = defaultdict(list)
    for month, features, targets in rows:
        if not TRAIN[0] <= month <= TRAIN[1]:
            raise ValueError("observation outside training window")
        groups[month].append((*features, *(max(-0.7, min(y, 0.7)) for y in targets)))
    if not groups:
        raise ValueError("empty fit")
    centered = []
    for month in sorted(groups):
        obs = groups[month]
        mu = tuple(map(fmean, zip(*obs, strict=True)))
        centered.extend(
            tuple(v - u for v, u in zip(row, mu, strict=True)) for row in obs
        )
    market, peer = fit.paired_ridge(centered)
    m0, p0 = fit.paired_ridge([row[1:] for row in centered])
    return {
        "market": market,
        "peer": peer,
        "market_without_eps": m0,
        "peer_without_eps": p0,
    }


def train(folder):
    inputs, labels = panel(folder, TRAIN)
    months = sorted({m for m, _ in inputs})
    if (
        len(months) != 8
        or len(inputs) != 359
        or month_index(TEST[0]) - month_index(months[-1]) < 15
    ):
        raise ValueError("unexpected training panel or embargo")
    rows = [
        (k[0], fit.raw_features(r), checked_targets(r, *labels[k]))
        for k, r in sorted(inputs.items())
    ]
    return coefficients(rows), {
        "n": len(rows),
        "issuers": len({code for _, code in inputs}),
        "months": months,
    }


def module(weights):
    return (
        '"""Frozen by research.hypogen2.desk_v22.replay. Last origin 2023-03."""\n\n'
        + "WEIGHTS = {\n"
        + "".join(f'    "{k}": {v!r},\n' for k, v in weights.items())
        + "}\n"
    )
