"""Six comparable quarterly hypotheses with a finite counterexample audit."""

from math import isfinite
from statistics import mean

from .reasoning_lab import check, enumerate_worlds, point_risk


def level(r, c, e):
    return check({"R": r, "C": c, "E": e, "O": r - c - e})


def options(p, last, prior):
    """All candidates use only three earlier statements, in USD millions."""
    for x in (p, last, prior):
        check(x)
        if x["C"] <= 0:
            raise ValueError("positive costs required")
    old, now, base = (x["R"] for x in (p, last, prior))
    annual = base * now / old
    rate = last["C"] / now
    burden = last["E"] / now
    worlds = list(enumerate_worlds({"p": p, "last": last, "prior": prior}))
    medoid, _ = point_risk(worlds, base)
    half = (annual + base) / 2
    return {
        "r1": level(medoid.R, medoid.C, medoid.E),
        "carry": level(
            annual, prior["C"] * last["C"] / p["C"], prior["E"] + last["E"] - p["E"]
        ),
        "seasonal": level(base, prior["C"], prior["E"]),
        "recent": level(now, last["C"], last["E"]),
        "growth": level(annual, annual * rate, annual * burden),
        "damped": level(
            half,
            half * (prior["C"] / base + rate) / 2,
            half * (prior["E"] / base + burden) / 2,
        ),
    }


def loss(f, y, base):
    return 50 * (abs(f["R"] - y["R"]) + abs(f["O"] - y["O"])) / base


def stress(history, center, *, quarter=2):
    """Change one economically interpretable coordinate to a past seasonal extreme."""
    r = center["R"]
    current = {"R": r, "C": center["C"] / r, "E": center["E"] / r}
    last = history[f"2026Q{quarter - 1}"]
    values = {"R": [], "C": [], "E": []}
    for year in (2024, 2025):
        for q in (1, 2):
            a, b = history[f"{year}Q{q}"], history[f"{year}Q{q + 1}"]
            values["R"].append(last["R"] * b["R"] / a["R"])
            for k in ("C", "E"):
                values[k].append(last[k] / last["R"] + b[k] / b["R"] - a[k] / a["R"])
    for k, vals in values.items():
        for which, value in (("min", min(vals)), ("max", max(vals))):
            z = dict(current)
            z[k] = value
            if z["C"] >= 0:
                yield k + "_" + which, level(z["R"], z["R"] * z["C"], z["R"] * z["E"])


def rank(history, *, quarter=2):
    if quarter not in (2, 3):
        raise ValueError("unsupported quarter")
    expected = {f"{y}Q{q}" for y in (2024, 2025) for q in (1, 2, 3)} | {
        f"2026Q{i}" for i in range(1, quarter)
    }
    if set(history) != expected:
        raise ValueError("unexpected pre-cutoff history")
    for x in history.values():
        check(x)
    nominees = options(
        history[f"2025Q{quarter - 1}"],
        history[f"2026Q{quarter - 1}"],
        history[f"2025Q{quarter}"],
    )
    base = history[f"2025Q{quarter}"]["R"]
    errors = {n: [] for n in nominees}
    for q in (1, 2):
        prior = history[f"2024Q{q + 1}"]
        replay = options(history[f"2024Q{q}"], history[f"2025Q{q}"], prior)
        for n, f in replay.items():
            errors[n].append(loss(f, history[f"2025Q{q + 1}"], prior["R"]))
    # A one percentage point floor prevents a single exact fit dominating the prior.
    raw = {n: 1 / (1 + mean(e)) for n, e in errors.items()}
    weights = {n: v / sum(raw.values()) for n, v in raw.items()}
    center = level(
        *(sum(weights[n] * x[k] for n, x in nominees.items()) for k in "RCE")
    )
    shocks = dict(stress(history, center, quarter=quarter))
    costs = {
        s: {n: loss(f, y, base) for n, f in nominees.items()} for s, y in shocks.items()
    }
    cards = {}
    for n, f in nominees.items():
        expected_loss = sum(weights[j] * loss(f, g, base) for j, g in nominees.items())
        regrets = {s: d[n] - min(d.values()) for s, d in costs.items()}
        worst = max(regrets, key=regrets.get)
        challenger = min(costs[worst], key=costs[worst].get)
        regret = regrets[worst]
        cards[n] = {
            "forecast": f,
            "expected": expected_loss,
            "robust": 0.75 * expected_loss + 0.25 * regret,
            "weight": weights[n],
            "history": errors[n],
            "worst": worst,
            "challenger": challenger,
            "max_regret": regret,
        }
    if not all(isfinite(v[k]) for v in cards.values() for k in ("expected", "robust")):
        raise ValueError("invalid candidate score")
    return {
        "cards": cards,
        "center": center,
        "shocks": shocks,
        "picks": {
            k: min(cards, key=lambda n: cards[n][k]) for k in ("expected", "robust")
        },
    }


def guarded_pick(ranking):
    """Exploratory abstention: override carry only on joint historical and stress dominance."""
    candidate = ranking["picks"]["robust"]
    base = ranking["cards"]["carry"]
    alt = ranking["cards"][candidate]
    dominates = (
        alt["expected"] < base["expected"]
        and alt["max_regret"] < base["max_regret"]
        and all(a < b for a, b in zip(alt["history"], base["history"], strict=True))
    )
    return candidate if dominates else "carry"
