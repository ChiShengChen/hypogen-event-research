"""Train only the policy. Never update the R4 generator using the ranking labels."""

from pathlib import Path

import numpy as np

from research.hypogen2.reasoning_r2.sources import read
from research.hypogen2.reasoning_r3.learn import split
from research_app.hypothesis_generation import build, context
from research_app.reasoning_rank import loss
from research_app.research_selection import EXTREME, SCHEMA, SOURCES, STATES, design

GENERATOR = Path(__file__).resolve().parents[1] / "reasoning_r4" / "model.json"
GRID = (0.005, 0.05, 0.5)


def samples(raw):
    generator = read(GENERATOR)
    data = []
    for row in raw:
        h, year, q = row["history"], row["year"], row["quarter"]
        if not 2015 <= year <= 2025:
            raise ValueError("unexpected training period")
        menu = build(generator, context(h, year, q))
        features = design(menu, h, year, q)
        costs = [
            loss(menu["candidates"][n]["forecast"], row["target"], menu["base"])
            for n in features
        ]
        hits = [int((v - min(costs)) * menu["base"] / 50 <= 1e-6) for v in costs]
        data.append(
            {
                "issuer": row["issuer"],
                "year": year,
                "x": list(features.values()),
                "loss": costs,
                "hit": [v / sum(hits) for v in hits],
                "signals": row["signals"],
            }
        )
    return data


def matrices(data, stats=None):
    if not data:
        raise ValueError("empty historical set")
    x = np.asarray([d["x"] for d in data])
    if x.ndim != 3 or x.shape[1] != 6:
        raise ValueError("incomplete menu")
    x = x.reshape(-1, x.shape[-1])
    if stats is None:
        stats = (x.mean(0).round(10), np.maximum(x.std(0), 0.001).round(10))
    z = np.column_stack(
        [np.ones(len(x)), np.clip((x - stats[0]) / stats[1], -5.0, 5.0)]
    )
    cost = np.asarray([d["loss"] for d in data], dtype=float)
    if not np.isfinite(z).all() or not np.isfinite(cost).all():
        raise ValueError("nonfinite input")
    return (
        z,
        {
            "hit": np.asarray([d["hit"] for d in data]).ravel(),
            "tail": (cost.ravel() > EXTREME).astype(float),
            "error": np.minimum(35.0, cost - cost.min(1, keepdims=True)).ravel(),
        },
        stats,
        cost,
    )


def solve(x, y, reg, binary=False):
    penalty = reg * len(y) * np.eye(x.shape[1])
    penalty[0, 0] = 1e-6
    beta = np.zeros(x.shape[1])
    if not binary:
        return np.linalg.solve(x.T @ x + penalty, x.T @ y)
    for _ in range(15):
        prob = 1 / (1 + np.exp(-np.clip(x @ beta, -32, 32)))
        w = np.maximum(1e-8, prob * (1 - prob))
        step = np.linalg.solve(
            (x.T * w) @ x + penalty, x.T @ (prob - y) + penalty @ beta
        )
        beta -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return beta


def tune(data):
    scores = {a: {r: [] for r in GRID} for a in ("hit", "tail", "error")}
    folds = []
    for k in range(4):
        train, valid = split(data, k)
        folds.append([len(train), len(valid)])
        x, y, stats, _ = matrices(train)
        z, t, _, costs = matrices(valid, stats)
        for a in y:
            for reg in GRID:
                logits = z @ solve(x, y[a], reg, a != "error")
                if a == "tail":
                    metric = (1 / (1 + np.exp(-np.clip(logits, -32, 32))) - t[a]) ** 2
                elif a == "hit":
                    index = np.argmax(logits.reshape(-1, 6), axis=1)
                    metric = (
                        t[a].reshape(-1, 6)[np.arange(len(valid)), index] > 0
                    ).astype(float)
                else:
                    index = np.argmin(np.maximum(0.0, logits.reshape(-1, 6)), axis=1)
                    metric = costs[np.arange(len(valid)), index]
                scores[a][reg].extend(metric.tolist())
    grid = {
        a: [round(float(np.mean(vals)), 9) for vals in sources.values()]
        for a, sources in scores.items()
    }
    selected = {
        a: GRID[(np.argmax if a == "hit" else np.argmin)(arr)]
        for a, arr in grid.items()
    }
    return selected, {
        "folds": folds,
        "penalties": list(GRID),
        "scores": grid,
        "selected": selected,
    }


def learn(raw):
    data = samples(raw)
    reg, stats = tune(data)
    x, y, norm, costs = matrices(data)
    model = {
        "schema": SCHEMA,
        "trained_through": 2025,
        "means": norm[0].tolist(),
        "scales": norm[1].tolist(),
    }
    for a in reg:
        model[a] = solve(x, y[a], reg[a], a != "error").round(10).tolist()
    residual = y["error"] - x @ model["error"]
    model["queries"] = {}
    for field in SOURCES:
        state = np.asarray([row["signals"][field] for row in data])
        if not set(state) <= set(STATES):
            raise ValueError("unknown observation")
        query = {"mass": [float(np.mean(state == s)) for s in STATES]}
        for s in STATES[1:]:
            idx = np.repeat(state == s, 6)
            if idx.sum() < 60:
                raise ValueError("insufficient state support")
            query[s] = solve(x[idx], residual[idx], 0.25).round(10).tolist()
        model["queries"][field] = query
    stats.update(
        issuers=len({d["issuer"] for d in data}),
        rows=len(data),
        validation=sum(d["year"] >= 2022 for d in data),
        extreme_frequency=round(float(np.mean(costs > EXTREME)), 8),
    )
    return model, stats
