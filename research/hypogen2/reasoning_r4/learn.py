"""Issuer-disjoint forward validation and robust conditional scenario fitting."""

from statistics import mean

import numpy as np

from research.hypogen2.reasoning_r3.learn import split
from research.hypogen2.reasoning_r3.sources import QUARTERS, YEARS, history, truth
from research_app.hypothesis_generation import (
    ANCHORS,
    SCHEMA,
    compose_menu,
    compositions,
    context,
    joint,
    location,
    movement,
    objective_table,
    project,
    select,
    support,
)
from research_app.reasoning_rank import loss

WIDTHS = (0.75, 1.0, 1.35)
BONUSES = (0.0, 1.0, 3.0, 8.0)


def examples(archive):
    data = []
    for issuer, periods in sorted(archive.items()):
        for year in YEARS:
            for q in QUARTERS:
                h, y = history(periods, year, q), truth(periods, year, q)
                if h and y:
                    ctx = context(h, year, q)
                    data.append(
                        {
                            "issuer": issuer,
                            "year": year,
                            "ctx": ctx,
                            "actual": y,
                            "target": movement(ctx["last"], y),
                        }
                    )
    return data


def rounded(x):
    return np.round(x, 10).tolist()


def fit(rows):
    """Three Huber-weighted ridge regressions and 25 aggregate joint residual cells."""
    if len(rows) < 125:
        raise ValueError("need at least five historical examples per cell")
    x = np.asarray([r["ctx"]["x"] for r in rows])
    y = np.asarray([r["target"] for r in rows])
    spread = np.asarray([r["ctx"]["scales"] for r in rows])
    if not all(np.isfinite(t).all() for t in (x, y, spread)) or (spread <= 0).any():
        raise ValueError("invalid fitting data")
    model = {
        "schema": SCHEMA,
        "trained_through": max(r["year"] for r in rows),
        "means": rounded(x.mean(0)),
        "scales": rounded(np.maximum(x.std(0), 0.001)),
        "coefficients": [],
    }
    z = np.clip((x - model["means"]) / model["scales"], -4, 4)
    design = np.column_stack([np.ones(len(z)), z])
    penalty = np.eye(design.shape[1]) * len(rows) * 0.08
    penalty[0, 0] = 0.0
    for j in range(3):
        target = y[:, j]
        w = np.ones(len(rows))
        for _ in range(8):
            lhs = (design.T * w) @ design + penalty
            coef = np.linalg.solve(lhs, (design.T * w) @ target)
            resid = np.abs(target - design @ coef)
            w = np.minimum(1.0, 1.5 * spread[:, j] / np.maximum(resid, 1e-10))
        model["coefficients"].append(rounded(coef))
    prediction = np.asarray([location(model, r["ctx"]) for r in rows])
    residual = (y - prediction) / spread
    cells = []
    for group in np.array_split(np.argsort(residual[:, 0], kind="stable"), 5):
        for idx in np.array_split(
            group[np.argsort(residual[group, 1], kind="stable")], 5
        ):
            cells.append(
                {
                    "offset": rounded(np.median(residual[idx], axis=0)),
                    "mass": len(idx) / len(rows),
                }
            )
    model["support"] = cells
    return model


def utility(ctx, forecasts, y):
    return int(any(joint(f, y, ctx["base"]) for f in forecasts)), min(
        loss(f, y, ctx["base"]) for f in forecasts
    )


def aggregate(scores):
    return {
        "n": len(scores),
        "joint": sum(h for h, _ in scores),
        "best_loss": round(mean(e for _, e in scores), 7),
    }


def pilot(rows):
    results = {(s, b): [] for s in WIDTHS for b in BONUSES}
    baseline = []
    folds = []
    for k in range(4):
        fit_rows, valid = split(rows, k)
        model = fit(fit_rows)
        folds.append({"fit": len(fit_rows), "validate": len(valid)})
        for r in valid:
            ctx, y = r["ctx"], r["actual"]
            baseline.append(utility(ctx, list(ctx["legacy"].values()), y))
            for width in WIDTHS:
                center, worlds = support(model, ctx, width)
                table = objective_table(ctx, center, worlds)
                for bonus in BONUSES:
                    selected = [table[0][n] for n in select(table, bonus)]
                    results[width, bonus].append(utility(ctx, selected, y))
    grid = [
        {"width": w, "bonus": b, **aggregate(scores)}
        for (w, b), scores in results.items()
    ]
    selected = min(grid, key=lambda r: (-r["joint"], r["best_loss"]))
    final = fit(rows)
    final.update(width=selected["width"], bonus=selected["bonus"])
    return final, {
        "rows": len(rows),
        "issuers": len({r["issuer"] for r in rows}),
        "folds": folds,
        "baseline": aggregate(baseline),
        "grid": grid,
        "selected": selected,
    }


# Fit the two remaining slots on training issuers only. Cap only the training utility.
WEIGHTS = (0.0, 2.0, 5.0, 10.0, 25.0)


def program_pairs(model, rows):
    examples_by_case = []
    for r in rows:
        ctx = r["ctx"]
        center = project(ctx["last"], location(model, ctx))
        options = compositions(ctx, center)
        forecasts = [ctx["legacy"][n] for n in ANCHORS] + list(options.values())
        examples_by_case.append(
            [
                (loss(f, r["actual"], ctx["base"]), joint(f, r["actual"], ctx["base"]))
                for f in forecasts
            ]
        )
    names = list(options)
    costs, hits = np.asarray(examples_by_case).T
    j, k = np.triu_indices(len(names), k=1)
    n = len(ANCHORS)
    covered = np.maximum(
        hits[:n].max(axis=0), np.maximum(hits[n + j], hits[n + k])
    ).mean(axis=1)
    avg = np.minimum(
        np.minimum(costs[:n].min(axis=0), 12.0), np.minimum(costs[n + j], costs[n + k])
    ).mean(axis=1)
    result = {}
    for w in WEIGHTS:
        best = int(np.argmin(avg - w * covered))
        result[w] = [names[j[best]], names[k[best]]]
    return result


def learn(archive):
    rows = examples(archive)
    final, stats = pilot(rows)
    outcomes = {w: [] for w in WEIGHTS}
    for fold in range(4):
        train, valid = split(rows, fold)
        model = fit(train)
        pairs = program_pairs(model, train)
        for r in valid:
            ctx, y = r["ctx"], r["actual"]
            center, worlds = support(model, ctx, final["width"])
            for w, programs in pairs.items():
                options = compose_menu(ctx, center, worlds, programs)
                outcomes[w].append(utility(ctx, list(options.values()), y))
    grid = [{"weight": w, **aggregate(v)} for w, v in outcomes.items()]
    best = min(grid, key=lambda r: (-r["joint"], r["best_loss"]))
    final["programs"] = program_pairs(final, rows)[best["weight"]]
    stats["composition"] = {
        "grid": grid,
        "selected": best,
        "programs": final["programs"],
    }
    return final, stats
