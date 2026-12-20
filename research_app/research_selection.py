"""R5 selection over frozen R4 menus. Prediction requires no third-party packages."""

from math import exp, isfinite, log
from statistics import mean

from .hypothesis_generation import generate, movement
from .reasoning_lab import check

SCHEMA = "hypogen-r5-selection-v1"
SOURCES = ("inventory", "receivables")
STATES = ("missing", "low", "flat", "high")
EXTREME = 20.0
ALERT = 0.20
COST = 0.05
ACTIONS = (
    "recent",
    "carry",
    "growth",
    "seasonal",
    "two_year__fixed",
    "learned__shared",
)


def clip(x, b):
    return min(b, max(-b, x))


def logistic(x):
    return 1 / (1 + exp(-clip(x, 32)))


def dot(x, beta):
    return sum(a * b for a, b in zip(x, beta, strict=True))


def design(menu, h, year, q):
    """Represent each available candidate, including a numerical duplicate's replacement."""
    cards = menu["candidates"]
    if len(cards) != 6:
        raise ValueError("six candidates required")
    base = menu["base"]
    last = h[f"{year}Q{q - 1}"]
    old = h[f"{year - 1}Q{q - 1}"]
    prior = h[f"{year - 1}Q{q}"]
    seasonal = [
        movement(h[f"{y}Q{q - 1}"], h[f"{y}Q{q}"]) for y in (year - 1, year - 2)
    ]
    annual = movement(old, last)
    forecasts = [check(c["forecast"]) for c in cards.values()]
    spans = [
        (max(f[k] for f in forecasts) - min(f[k] for f in forecasts)) / base
        for k in ("R", "O")
    ]
    shared = [
        int(q == 3),
        log(base) / 10,
        last["O"] / last["R"],
        prior["O"] / base,
        *annual,
        *spans,
        *[abs(a - b) for a, b in zip(*seasonal, strict=True)],
    ]
    out = {}
    for n, c in sorted(cards.items()):
        f = c["forecast"]
        shift = movement(last, f)
        x = (
            shared
            + [float(n == a) for a in ACTIONS]
            + [
                c["win_probability"],
                c["expected_loss_pct"] / 10,
                c["joint_probability"],
            ]
        )
        for j, s in enumerate(shift):
            a, b = seasonal[0][j], seasonal[1][j]
            x.extend(
                [s, abs(s), abs(s - a), abs(s - b), abs(s - (a + b) / 2), s * annual[j]]
            )
        for k in ("R", "O"):
            diff = (f[k] - mean(v[k] for v in forecasts)) / base
            x.extend(
                [
                    diff,
                    abs(diff),
                    abs(f[k] - prior[k]) / base,
                    abs(f[k] - last[k]) / base,
                ]
            )
        x.extend(
            [
                float(n == a) * v
                for a in ACTIONS
                for v in (annual[0], abs(annual[0]), annual[1], spans[0], spans[1])
            ]
        )
        if not all(isfinite(v) for v in x):
            raise ValueError("nonfinite candidate feature")
        out[n] = [clip(v, 3.0) for v in x]
    return out


def scale(features, model):
    return [1.0] + [
        clip((x - m) / s, 5.0)
        for x, m, s in zip(features, model["means"], model["scales"], strict=True)
    ]


def score(model, features):
    if model["schema"] != SCHEMA or len(features) != 6:
        raise ValueError("invalid selector input")
    z = {n: scale(x, model) for n, x in sorted(features.items())}
    raw = {n: logistic(dot(x, model["hit"])) for n, x in z.items()}
    scores = {}
    for n, x in z.items():
        risk = logistic(dot(x, model["tail"]))
        scores[n] = {
            "win": raw[n] / sum(raw.values()),
            "regret": max(0.0, dot(x, model["error"])),
            "tail": risk,
            "alert": risk >= ALERT,
        }
    return scores, z


def scenarios(model, z, scores, field):
    """Center each hypothetical update over valid states. Missing evidence is neutral."""
    query = model["queries"][field]
    mass = query["mass"]
    if len(mass) != 4 or min(mass) < 0 or abs(sum(mass) - 1) > 1e-8 or mass[0] >= 1:
        raise ValueError("invalid evidence weights")
    base = {n: c["regret"] for n, c in scores.items()}
    levels = {"missing": base}
    for s in STATES[1:]:
        levels[s] = {}
    for n, x in z.items():
        shifts = [dot(x, query[k]) for k in STATES[1:]]
        mu = dot(mass[1:], shifts) / (1 - mass[0])
        for k, v in zip(STATES[1:], shifts, strict=True):
            levels[k][n] = base[n] + v - mu
    # Relative scores may be negative. Only differences within a scenario matter.
    choices = {s: min(v, key=v.get) for s, v in levels.items()}
    first = choices["missing"]
    reductions = [levels[k][first] - levels[k][choices[k]] for k in STATES]
    value = dot(mass, reductions)
    i = max(range(1, 4), key=lambda j: mass[j] * reductions[j])
    rival = choices[STATES[i]]
    return {
        "value": value,
        "choices": choices,
        "counterexample": {
            "state": STATES[i],
            "challenger": rival,
            "gain": reductions[i],
        },
        "relative": levels,
    }


def plan(model, features, cost=COST):
    if not isfinite(cost) or cost < 0:
        raise ValueError("negative or invalid query cost")
    scores, z = score(model, features)
    hit = max(scores, key=lambda n: scores[n]["win"])
    error = min(scores, key=lambda n: scores[n]["regret"])
    options = {f: scenarios(model, z, scores, f) for f in SOURCES}
    best = max(SOURCES, key=lambda f: options[f]["value"])
    field = best if options[best]["value"] > cost else None
    return {
        "scores": scores,
        "hit": hit,
        "error": error,
        "ask": field,
        "cost": cost,
        "options": options,
    }


def apply(decision, evidence=None):
    field = decision["ask"]
    if evidence is None:
        return decision["error"]
    if field is None or evidence["field"] != field or evidence["state"] not in STATES:
        raise ValueError("unexpected query response")
    return decision["options"][field]["choices"][evidence["state"]]


def select(model, generator, h, year, q, *, lookup=None, cost=COST):
    if type(year) is not int or year <= model["trained_through"]:
        raise ValueError("test year overlaps training")
    menu = generate(generator, h, year, q)
    decision = plan(model, design(menu, h, year, q), cost)
    receipt = (
        lookup(decision["ask"]) if lookup is not None and decision["ask"] else None
    )
    pick = apply(decision, receipt)
    return {
        "menu": menu,
        "decision": decision,
        "evidence": receipt,
        "selected": pick,
        "alert": decision["scores"][pick]["alert"],
    }
