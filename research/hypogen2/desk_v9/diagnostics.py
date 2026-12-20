"""Post-hoc diagnostics only. No changes to the registered comparison or any forecast."""

import json
import sys
from pathlib import Path
from statistics import fmean

from .evaluate import save


def shrinkage(rows):
    """L(w) = mean |w*x-y| in percentage points, on a common, fixed panel."""
    xy = [
        (
            100 * (r["market"]["prices"]["both"] - r["close"]) / r["close"],
            100 * (r["end"] - r["close"]) / r["close"],
        )
        for r in rows
        if r["price_status"] == "scored"
    ]
    if not xy:
        return None
    slope = fmean(-x if y > 0 else x if y < 0 else abs(x) for x, y in xy)
    return {
        "n": len(xy),
        "flat_right_derivative_pp": slope,
        "nonnegative_weight_cannot_improve": slope >= 0,
        "always_up_hits": sum(y > 0 for x, y in xy),
        "model_direction_hits": sum(
            (x > 0) - (x < 0) == (y > 0) - (y < 0) for x, y in xy
        ),
        "correct_total_move_pp": sum(abs(x) for x, y in xy if x * y > 0) / len(xy),
        "wrong_total_move_pp": sum(abs(x) for x, y in xy if x * y <= 0) / len(xy),
        "grid": {
            str(w): fmean(abs(w * x - y) for x, y in xy)
            for w in (0, 0.05, 0.1, 0.25, 0.5, 0.75, 1)
        },
    }


def diagnose(rows):
    prices = [r for r in rows if r["price_status"] == "scored"]
    eps = [r for r in rows if r["eps_status"] == "scored"]
    # Explain why an improvement in the first quarter may be absorbed by the next three.
    first = [
        abs(r["projection"]["paths"]["v6"][0] - r["actual"][0])
        - abs(r["projection"]["paths"]["v4"][0] - r["actual"][0])
        for r in eps
    ]
    full = [r["eps_errors"]["v6"] - r["eps_errors"]["v4"] for r in eps]
    return {
        "scope": "exploratory_after_scoring",
        "all": shrinkage(prices),
        "strict": shrinkage([r for r in prices if r["strict"]]),
        "period": {
            k: shrinkage([r for r in prices if r["period"] == k])
            for k in sorted({r["period"] for r in prices})
        },
        "group": {
            g: shrinkage([r for r in prices if r["group"] == g]) for g in ("C", "D")
        },
        "eps": {
            "n": len(eps),
            "first_delta": fmean(first),
            "total_delta": fmean(full),
            "first_gain": sum(v < -1e-9 for v in first),
            "gain_retained": sum(
                a < -1e-9 and b < -1e-9 for a, b in zip(first, full, strict=True)
            ),
            "gain_reversed": sum(
                a < -1e-9 and b > 1e-9 for a, b in zip(first, full, strict=True)
            ),
        },
    }


if __name__ == "__main__":
    for folder in sys.argv[1:]:
        path = Path(folder)
        save(
            path / "diagnostics.json",
            diagnose(json.loads((path / "scores.json").read_bytes())),
        )
