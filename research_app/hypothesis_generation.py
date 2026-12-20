"""Conditional scenario generation with a fixed six-answer budget and auditable bridges."""

import itertools
from math import exp, isfinite, log
from statistics import median

from .dual_objective import NAMES, describe
from .reasoning_lab import check
from .reasoning_rank import level, loss

SCHEMA = "hypogen-joint-scenarios-v1"
SIZE = 6
FIELDS = ("R", "O", "C", "E")


def bound(x, b):
    return min(b, max(-b, x))


def movement(old, new):
    """Log sales change, margin-independent profit change and cost intensity change."""
    return (
        log(new["R"] / old["R"]),
        (new["O"] - old["O"]) / old["R"],
        new["C"] / new["R"] - old["C"] / old["R"],
    )


def context(history, year, q, record=None):
    record = describe(history, year, q) if record is None else record

    def obs(y, j):
        return history[f"{y}Q{j}"]

    last = obs(year, q - 1)
    p = obs(year - 1, q - 1)
    base = record["base"]
    same = [movement(obs(y, q - 1), obs(y, q)) for y in (year - 1, year - 2)]
    transitions = [
        movement(obs(y, j), obs(y, j + 1)) for y in (year - 1, year - 2) for j in (1, 2)
    ]
    recent = movement(obs(year, 1), last)
    annual = movement(p, last)
    old = movement(obs(year - 2, q - 1), p)
    feats = [
        float(q == 3),
        log(last["R"]),
        last["C"] / last["R"],
        last["O"] / last["R"],
    ]
    scales = []
    for j, floor in enumerate((0.035, 0.02, 0.015)):
        typical = median(abs(t[j]) for t in transitions)
        spread = abs(same[0][j] - same[1][j])
        scales.append(min(0.25, floor + 0.35 * spread + 0.35 * typical))
        feats.extend(
            (same[0][j], same[1][j], spread, annual[j], old[j], recent[j], typical)
        )
    return {
        "last": last,
        "comparables": (p, obs(year - 1, q), obs(year - 2, q - 1), obs(year - 2, q)),
        "base": base,
        "x": [bound(v, 18 if i == 1 else 1) for i, v in enumerate(feats)],
        "scales": scales,
        "legacy": record["forecasts"],
    }


def project(last, shift):
    sales = last["R"] * exp(bound(shift[0], 1.4))
    income = last["O"] + last["R"] * bound(shift[1], 1.0)
    cost = sales * max(0.0001, last["C"] / last["R"] + bound(shift[2], 0.8))
    return level(sales, cost, sales - cost - income)


def location(model, ctx):
    z = [
        bound((v - m) / s, 4)
        for v, m, s in zip(ctx["x"], model["means"], model["scales"], strict=True)
    ]
    return [
        sum(a * b for a, b in zip([1.0, *z], coef, strict=True))
        for coef in model["coefficients"]
    ]


def support(model, ctx, width):
    center = location(model, ctx)
    points = []
    for group in model["support"]:
        shift = [
            a + width * b * c
            for a, b, c in zip(center, ctx["scales"], group["offset"], strict=True)
        ]
        points.append((project(ctx["last"], shift), group["mass"]))
    if (
        not points
        or any(not isfinite(w) or w <= 0 for _, w in points)
        or abs(sum(w for _, w in points) - 1) > 1e-8
    ):
        raise ValueError("invalid probability support")
    return project(ctx["last"], center), points


def joint(f, y, base):
    return abs(f["R"] - y["R"]) <= 0.03 * base and abs(f["O"] - y["O"]) <= 0.02 * base


def same(a, b, base):
    return all(abs(a[k] - b[k]) <= base * 1e-9 for k in ("R", "O"))


def pool(ctx, center, worlds, simple=False):
    """Internal search can be larger than the exposed answer set."""
    last = ctx["last"]
    result = {}

    def add(key, item):
        if not any(same(item, c, ctx["base"]) for c in result.values()):
            result[key] = item

    add("recent", ctx["legacy"]["recent"])
    add("center", center)
    if not simple:
        for i, (f, _) in enumerate(worlds):
            add(f"scenario_{i + 1:02}", f)
        for name in NAMES:
            add(name, ctx["legacy"][name])
    if simple or len(result) < SIZE:
        shift = movement(last, center)
        for j, k in enumerate(("sales", "income")):
            for sign, direction in ((-1, "down"), (1, "up")):
                delta = list(shift)
                delta[j] += sign * ctx["scales"][j]
                add(k + "_" + direction, project(last, delta))
    # Degenerate coinciding outputs get a deterministic perturbation, never a duplicate slot.
    for i in range(1, SIZE + 2):
        if len(result) >= SIZE:
            break
        add(f"offset_{i}", project(last, (0.0, 0.01 * i, 0.0)))
    if len(result) < SIZE:
        raise ValueError("not enough distinct forecasts")
    return result


ANCHORS = ("recent", "carry", "growth", "seasonal")


def compositions(ctx, center):
    """Combine independent sales paths with accounting mechanisms, without target data."""
    last = ctx["last"]
    p, prior, old, older = ctx["comparables"]
    current = last["R"]
    annual = ctx["legacy"]["growth"]["R"]
    earlier = current * older["R"] / old["R"]

    def ratio(x, k):
        return x[k] / x["R"]

    paths = {
        "now": current,
        "annual": annual,
        "last_year": prior["R"],
        "two_year": (annual + earlier) / 2,
        "midpoint": (annual + current) / 2,
        "additive": max(0.1 * current, current + prior["R"] - p["R"]),
        "learned": center["R"],
        "blend": (annual + center["R"]) / 2,
    }
    out = {
        "r1": ctx["legacy"]["r1"],
        "damped": ctx["legacy"]["damped"],
        "center": center,
    }
    for path, r in paths.items():

        def make(label, c, e, r=r, path=path):
            if c <= 0:
                c = 0.0001 * r
            out[path + "__" + label] = level(r, c, e)

        # Different assumptions for cost intensity and the remaining operating burden.
        cost = r * ratio(last, "C")
        make("stable", cost, r * ratio(last, "E"))
        make("fixed", cost, last["E"])
        make("season", r * ratio(prior, "C"), r * ratio(prior, "E"))
        make("bridge", cost, last["E"] + prior["E"] - p["E"])
        make("learned", r * ratio(center, "C"), r * ratio(center, "E"))
        for name, scale in (("repeat", 1.0), ("half", 0.5)):

            def intensity(k, s=scale):
                return ratio(last, k) + s * (ratio(prior, k) - ratio(p, k))

            make(name, r * intensity("C"), r * intensity("E"))
        make(
            "shared",
            r * (ratio(last, "C") + ratio(prior, "C")) / 2,
            r * (ratio(last, "E") + ratio(prior, "E")) / 2,
        )
    return out


def compose_menu(ctx, center, worlds, programs):
    """Protected anchors followed by the two learned complementary programs."""
    paths = compositions(ctx, center)
    if len(programs) != 2 or any(k not in paths for k in programs):
        raise ValueError("expected two known programs")
    options = {n: ctx["legacy"][n] for n in ANCHORS}
    options.update({k: paths[k] for k in programs})
    result = {}

    def add(k, f):
        if not any(same(f, g, ctx["base"]) for g in result.values()):
            result[k] = f

    for k, f in options.items():
        add(k, f)
    if len(result) < SIZE:
        for k, f in pool(ctx, center, worlds).items():
            if len(result) == SIZE:
                break
            add(k, f)
    if len(result) != SIZE:
        raise ValueError("degenerate menu")
    return result


def objective_table(ctx, center, worlds, simple=False, choices=None):
    choices = pool(ctx, center, worlds, simple) if choices is None else choices
    costs = {
        k: [loss(f, y, ctx["base"]) for y, _ in worlds] for k, f in choices.items()
    }
    cover = {
        k: [joint(f, y, ctx["base"]) for y, _ in worlds] for k, f in choices.items()
    }
    return choices, costs, cover, [w for _, w in worlds]


def select(table, bonus):
    """Greedy improvement in the scenario-weighted best loss and any-answer coverage."""
    choices, costs, cover, mass = table
    picked = [n for n in ("recent", "center") if n in choices]
    best = [min(costs[n][i] for n in picked) for i in range(len(mass))]
    seen = [any(cover[n][i] for n in picked) for i in range(len(mass))]

    def gain(n):
        return sum(
            w
            * (max(0.0, best[i] - costs[n][i]) + bonus * (not seen[i] and cover[n][i]))
            for i, w in enumerate(mass)
        )

    while len(picked) < SIZE:
        key = max((k for k in choices if k not in picked), key=gain)
        picked.append(key)
        for i in range(len(mass)):
            best[i] = min(best[i], costs[key][i])
            seen[i] = seen[i] or cover[key][i]
    return picked


def bridge(last, f):
    """Exact change in operating income, separating sales and both expense shares."""
    scale = f["R"] / last["R"]
    contributions = {
        "sales": (scale - 1) * last["O"],
        "cost_share": last["C"] * scale - f["C"],
        "other_share": last["E"] * scale - f["E"],
    }
    return {
        "delta": f["O"] - last["O"],
        "terms": contributions,
        "largest": max(contributions, key=lambda x: abs(contributions[x])),
    }


def discriminator(name, forecasts, base):
    """A measurable separation of the nearest competing predictions, not causal proof."""
    a = forecasts[name]
    n = min(
        (k for k in forecasts if k != name), key=lambda k: loss(a, forecasts[k], base)
    )
    b = forecasts[n]
    field = max(
        ("R", "O"), key=lambda k: abs(a[k] - b[k]) / (0.03 if k == "R" else 0.02)
    )
    return {
        "alternative": n,
        "field": field,
        "threshold": (a[field] + b[field]) / 2,
        "predicted_side": "above" if a[field] > b[field] else "below",
    }


def question(forecasts, weights):
    """Best balanced binary question on the six representative hypotheses."""
    best = None
    for k in FIELDS:
        values = sorted({f[k] for f in forecasts.values()})
        for a, b in itertools.pairwise(values):
            midpoint = (a + b) / 2
            lower = [n for n, f in forecasts.items() if f[k] < midpoint]
            mass = sum(weights[n] for n in lower)
            gain = min(mass, 1 - mass)
            if best is None or gain > best[0]:
                best = (
                    gain,
                    {
                        "field": k,
                        "threshold": midpoint,
                        "below": lower,
                        "otherwise": [n for n in forecasts if n not in lower],
                        "below_mass": mass,
                    },
                )
    if best is None:
        raise ValueError("identical hypotheses")
    return best[1]


def build(model, ctx, *, simple=False, pilot=False):
    if model.get("schema") != SCHEMA:
        raise ValueError("unknown generator")
    center, worlds = support(model, ctx, model["width"])
    programs = None if simple or pilot else model["programs"]
    menu = compose_menu(ctx, center, worlds, programs) if programs else None
    table = objective_table(ctx, center, worlds, simple, menu)
    choices, costs, cover, mass = table
    picked = (
        list(choices)[:SIZE] if simple or programs else select(table, model["bonus"])
    )
    forecasts = {n: choices[n] for n in picked}
    weights = dict.fromkeys(picked, 0.0)
    for i, w in enumerate(mass):
        v = min(costs[k][i] for k in picked)
        winners = [k for k in picked if (costs[k][i] - v) * ctx["base"] / 50 <= 1e-6]
        for k in winners:
            weights[k] += w / len(winners)
    expected = {
        k: sum(w * c for w, c in zip(mass, costs[k], strict=True)) for k in picked
    }
    cards = {
        k: {
            "forecast": check(f),
            "win_probability": weights[k],
            "expected_loss_pct": expected[k],
            "joint_probability": sum(
                w for w, c in zip(mass, cover[k], strict=True) if c
            ),
            "bridge": bridge(ctx["last"], f),
            "test": discriminator(k, forecasts, ctx["base"]),
        }
        for k, f in forecasts.items()
    }
    return {
        "picks": {
            "hit": max(picked, key=weights.get),
            "error": min(picked, key=expected.get),
        },
        "candidates": cards,
        "next_question": question(forecasts, weights),
        "pool_size": len(choices),
        "base": ctx["base"],
    }


def generate(model, history, year, quarter):
    """Use only the seven or eight calendar statements available before the target."""
    if type(year) is not int or year <= model["trained_through"]:
        raise ValueError("forecast year overlaps training")
    return build(model, context(history, year, quarter))
