"""Generate competing explanations and choose experiments under explicit assumptions."""

from dataclasses import dataclass
from math import isfinite, log2

from .causal_research import bridge

# A single pair is selected from the reconciled accounts, not from later text.
PAIRS = {
    "sales": (
        (
            "volume",
            "units shipped",
            "transactions at fixed realized price",
            "Unit shipments and orders at unchanged prices",
            "units volume shipments orders demand",
        ),
        (
            "price",
            "realized price",
            "net prices at fixed units",
            "Like-for-like realized prices and discounts",
            "pricing price average selling prices discounts",
        ),
    ),
    "margin": (
        (
            "inputs",
            "unit input cost",
            "unit production cost at fixed mix",
            "Unit freight, labor and material costs at constant mix",
            "cost of sales material input costs tariffs freight inflation",
        ),
        (
            "mix",
            "mix share",
            "product weights at fixed unit margins",
            "Premium share and margins within each product",
            "product mix favorable unfavorable gross margin mix",
        ),
    ),
    "burden": (
        (
            "payroll",
            "recurring pay",
            "staffing or compensation",
            "Recurring headcount and pay excluding awards",
            "personnel headcount compensation salaries employee expenses",
        ),
        (
            "exception",
            "exceptional expense",
            "a nonrecurring operating item",
            "Operating charges excluding ordinary payroll",
            "restructuring impairment legal settlement severance one time expenses",
        ),
    ),
}


def rivals(old, new):
    b = bridge(old, new)
    terms = b["terms"]
    terms_by_path = {
        "sales": terms["scale"] + terms["interaction"] / 2,
        "margin": terms["margin"] + terms["interaction"] / 2,
        "burden": terms["burden"],
    }
    path = max(terms_by_path, key=lambda k: abs(terms_by_path[k]))
    move = {
        "sales": b["growth_pct"],
        "margin": b["gross_margin_pp"],
        "burden": new["E"] - old["E"],
    }[path]
    if abs(move) < 1e-10:
        return {"path": None, "bridge": b, "models": []}
    models = []
    for id_, observable, cause, test, query in PAIRS[path]:
        amount = -move if id_ == "inputs" else move
        sign = "up" if amount > 0 else "down"
        unit = {"sales": "%", "margin": "pp", "burden": "USD m"}[path]
        if id_ == "mix":
            unit = "pp margin contribution"
        if id_ == "inputs":
            unit = "pp of sales at fixed prices"
        models.append(
            {
                "id": id_,
                "path": [cause, path, "operating income"],
                "observable": observable,
                "direction": sign,
                "requirement": amount,
                "unit": unit,
                "probe": test,
                "query": query,
                "reject": f"At matched scope, reject {id_} as sole driver if {observable} cannot account for {amount:+.4g} {unit}.",
            }
        )
    return {"path": path, "bridge": b, "contributions": terms_by_path, "models": models}


def distribution(v):
    p = tuple(v)
    if (
        len(p) < 2
        or any(not isfinite(x) or x < 0 for x in p)
        or not 0 < sum(p) < float("inf")
    ):
        raise ValueError("invalid weights")
    return tuple(x / sum(p) for x in p)


def entropy(weights):
    return -sum(x * log2(x) for x in distribution(weights) if x)


@dataclass(frozen=True)
class Probe:
    """Per-model P(positive | observed). Missingness is assumed uninformative."""

    name: str
    likelihood: tuple
    availability: float = 1.0
    cost: float = 0.0
    group: str = ""

    def __post_init__(self):
        if (
            not self.name
            or len(self.likelihood) < 2
            or any(not 0 <= v <= 1 for v in (*self.likelihood, self.availability))
            or not isfinite(self.cost)
            or self.cost < 0
        ):
            raise ValueError("invalid probe")

    def branches(self, prior):
        p = distribution(prior)
        weights = [
            tuple(a * b for a, b in zip(p, self.likelihood, strict=True)),
            tuple(a * (1 - b) for a, b in zip(p, self.likelihood, strict=True)),
        ]
        for outcome, w in zip((True, False), weights, strict=True):
            if self.availability * sum(w) > 0:
                yield outcome, self.availability * sum(w), distribution(w)
        if self.availability < 1:
            yield None, 1 - self.availability, p

    def posterior(self, prior, outcome):
        for value, _, posterior in self.branches(prior):
            if outcome is value:
                return posterior
        raise ValueError("impossible evidence")

    def gain(self, prior):
        return max(
            0.0,
            entropy(prior)
            - sum(mass * entropy(p) for _, mass, p in self.branches(prior)),
        )


def plan(prior, tests, used=(), *, budget=1.0):
    """Greedy expected information in bits minus an explicit acquisition penalty."""
    if not isfinite(budget) or budget < 0:
        raise ValueError("invalid budget")
    p = distribution(prior)
    seen = set()
    ranked = []
    for t in tests:
        if t.name in seen:
            raise ValueError("duplicate test")
        seen.add(t.name)
        if (t.group or t.name) in used or t.cost > budget:
            continue
        gain = t.gain(p)
        if gain > t.cost + 1e-12:
            ranked.append({"name": t.name, "bits": gain, "net": gain - t.cost})
    return sorted(ranked, key=lambda x: (-x["net"], x["name"]))


def recommend(pair, first):
    """No peeking at unrequested records. Penalize repeating a previously covered probe."""
    from .research_archive import tokens

    models = pair["models"]
    if not models:
        return []
    words = tokens(first)
    probes = []
    for i, m in enumerate(models):
        covered = len(words & tokens(m["query"]))
        # Redundancy discount, not an empirically fitted probability.
        probes.append(
            Probe(
                m["id"],
                (0.85, 0.15, 0.35) if i == 0 else (0.15, 0.85, 0.35),
                0.8 / (1 + covered),
                0.015,
            )
        )
    return plan((0.4, 0.4, 0.2), probes)


def design(prior, tests, horizon=2, *, goal="information", used=()):
    """Optimize up to two questions including the option to stop.

    Tests are independent conditional on the model. Cost must be in bits
    (information) or expected error units (top1) respectively.
    """
    if (
        goal not in ("information", "top1")
        or type(horizon) != int
        or not 0 <= horizon <= 2
    ):
        raise ValueError("invalid design")
    if len({t.name for t in tests}) != len(tests):
        raise ValueError("duplicate test")
    p = distribution(prior)
    initial = entropy(p) if goal == "information" else 1 - max(p)
    best = {"name": None, "loss": initial, "gain": 0.0}
    if horizon == 0:
        return best
    for t in sorted(tests, key=lambda t: t.name):
        group = t.group or t.name
        if group in used:
            continue
        loss = t.cost + sum(
            prob
            * design(post, tests, horizon - 1, goal=goal, used=(*used, group))["loss"]
            for _, prob, post in t.branches(p)
        )
        if loss < best["loss"] - 1e-12:
            best = {"name": t.name, "loss": loss, "gain": initial - loss}
    return best
