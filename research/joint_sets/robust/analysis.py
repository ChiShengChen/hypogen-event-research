"""Exact error-rate integrals, polynomial crossings and paired inference from saved outcomes."""

import csv
import json
import numpy as np
from numpy.polynomial import Polynomial
from .core import FLIPS
from .simulate import METHODS, HERE, N


def read(name):
    with (HERE / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def utilities():
    cols = {}
    for name in METHODS:
        rows = read(f"trees_{name}.csv")
        assert [int(row["tree"]) for row in rows] == list(range(N))
        cols[name] = np.array([[float(r[f"m{i:03b}"]) for i in range(8)] for r in rows])
    return cols


X = Polynomial([0.0, 1.0])
BASIS = [X ** int(k) * (1 - X) ** (3 - int(k)) for k in FLIPS.sum(axis=1)]


def curve(x):
    return sum(f * float(y) for f, y in zip(BASIS, x))


def integral_weights(limit=0.5):
    return np.array([f.integ()(limit) / limit for f in BASIS])


def roots(poly):
    return sorted(
        {
            round(float(r.real), 12)
            for r in poly.roots()
            if abs(r.imag) < 1e-8 and 0 <= r.real <= 1
        }
    )


def features(poly):
    points = roots(poly)
    slope = poly.deriv()
    s = [float(slope(x)) for x in [0, 1, *roots(slope.deriv())]]
    vals = [float(poly(x)) for x in [0, 1, *roots(slope)]]
    return dict(
        coeff=poly.coef.tolist(),
        roots=points,
        first=0 if poly(0) <= 0 else next(iter(points), None),
        slope_range=[min(s), max(s)],
        min=min(vals),
        max=max(vals),
    )


def inference(table):
    w = integral_weights()
    means = {k: x @ w for k, x in table.items()}
    comparisons = ("N", "I", "S")
    delta = np.stack([means["R"] - means[k] for k in comparisons], axis=1)
    rng = np.random.default_rng(140016)
    bootstrap = np.vstack(
        [
            delta[rng.integers(0, len(delta), (100, len(delta)))].mean(axis=1)
            for _ in range(100)
        ]
    )
    tail = 0.05 / (2 * len(comparisons))
    low, high = np.quantile(bootstrap, [tail, 1 - tail], axis=0)
    return dict(
        average={k: float(x.mean()) for k, x in means.items()},
        robust_minus={
            k: dict(
                delta=float(delta[:, j].mean()), lo=float(low[j]), hi=float(high[j])
            )
            for j, k in enumerate(comparisons)
        },
        all_lower_bounds_positive=bool((low > 0).all()),
    )


def analyze():
    table = utilities()
    curves = {k: curve(x.mean(axis=0)) for k, x in table.items()}
    for row in read("curve.csv"):
        assert abs(curves[row["policy"]](float(row["rate"])) - float(row["net"])) < 1e-9
    result = inference(table)
    result["gain_vs_I"] = {
        k: features(p - curves["I"]) for k, p in curves.items() if k != "I"
    }
    result["relative"] = {
        key: features(curves[a] - curves[b])
        for key, a, b in [
            ("R_vs_N", "R", "N"),
            ("R_vs_S", "R", "S"),
            ("N_vs_S", "N", "S"),
        ]
    }
    firms = read("issuers.csv")
    D = np.array([float(r["R"]) - float(r["N"]) for r in firms])
    result["history_R_vs_N"] = dict(
        delta=float(D.mean()),
        win=int(sum(D > 0)),
        tie=int(sum(D == 0)),
        loss=int(sum(D < 0)),
    )
    result["audit_max"] = {
        k: max(float(r[k]) for r in read("audit.csv"))
        for k in ("nominal_error", "max_tv", "max_bound_fraction", "max_regret")
    }
    (HERE / "summary.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    print(json.dumps(analyze(), indent=2))
