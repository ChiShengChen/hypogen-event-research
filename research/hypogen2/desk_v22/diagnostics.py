"""Post-hoc rank controls only. Never adjust the frozen coefficients from here."""

from collections import defaultdict
from itertools import combinations
from math import exp
from statistics import fmean

from ..desk_v12.replay import mean
from ..desk_v21.fit import raw_features
from . import fit
from .score import rank_metrics, sign


def remove_eps(raw):
    """Remove the direct V26 projected-EPS multiplier, keeping its other factors."""
    factor = exp(raw_features(raw)[0] / 3)
    return {
        "eps_only": factor - 1,
        "no_eps_factor": raw["v26"] / raw["spot"] / factor - 1,
    }


def earlier(folder):
    """The prior calendar includes V22 training data. Never evaluate V22 here."""
    archive, labels = fit.panel(folder, ("2022-03", "2024-05"))
    rows = []
    for k in sorted(archive):
        r = archive[k]
        a, context = labels[k]
        _, peer = fit.checked_targets(r, a, context)
        rows.append(
            {
                "peer": {
                    "month": k[0],
                    "code": k[1],
                    "sector": a["sector"],
                    "target": peer,
                    "v26_raw": r["v26"] / r["spot"] - 1,
                }
            }
        )
    return {"n": len(rows), "metrics": decompose(archive, rows, include_model=False)}


def decompose(archive, rows, *, include_model=True):
    groups = defaultdict(list)
    for pair in rows:
        p = pair["peer"]
        key = p["month"], p["code"]
        groups[key[0]].append(p | remove_eps(archive[key]))
    result = {}
    arms = ["v26_raw", "eps_only", "no_eps_factor"]
    if include_model:
        arms.append("v22")
    for arm in arms:
        months = {m: rank_metrics(group, arm) for m, group in sorted(groups.items())}
        valid = [t["ic"] for t in months.values() if t["ic"] is not None]
        result[arm] = {
            "monthly": months,
            "mean_ic": mean(valid),
            "positive_months": sum(v > 0 for v in valid),
            "agreement": mean(
                d["agreement"] for d in months.values() if d["agreement"] is not None
            ),
        }
    return result


def mutual_pairs(rows):
    """Same-month V9 issuers listing each other in their origin peer sets."""
    methods = ("v22", "v20", "eps_only", "without_eps")
    groups = defaultdict(list)
    seen = set()
    for item in rows:
        k = item["month"], item["code"]
        if k in seen:
            raise ValueError("duplicate issuer")
        groups[k[0]].append(item)
        seen.add(k)
    included, monthly = set(), {}
    for month, group in sorted(groups.items()):
        credit = {k: [] for k in methods}
        pairs = 0
        for a, b in combinations(group, 2):
            if b["code"] not in a["peers"] or a["code"] not in b["peers"]:
                continue
            y = sign(a["change"] - b["change"])
            if not y:
                continue
            pairs += 1
            included.update(((month, a["code"]), (month, b["code"])))
            for k in methods:
                credit[k].append((1 + y * sign(a[k] - b[k])) / 2)
        if pairs:
            monthly[month] = {
                "pairs": pairs,
                **{k: fmean(v) for k, v in credit.items()},
            }
    return {
        "paired_rows": len(included),
        "paired_firms": len({code for _, code in included}),
        "eligible": len(rows),
        "pairs": sum(v["pairs"] for v in monthly.values()),
        "monthly": monthly,
        "agreement": {k: mean(v[k] for v in monthly.values()) for k in methods},
    }
