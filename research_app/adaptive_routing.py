"""V27 estimates a statement using completed pairs and only the paid event signals."""

from dataclasses import dataclass
from decimal import Decimal as D
from statistics import median

from . import active_forecast as active
from . import economic_forecast as econ
from . import historical_sec as sec
from . import sequential_forecast as seq
from .earnings_baseline import fmt

PRIOR = {"elasticity": D(".60"), "carry": D(".15"), "history": D(".25")}
FLOORS = {
    "revenue": D(".10"),
    "gross_margin": D(".04"),
    "opex": D(".05"),
    "tax_rate": D(".10"),
}
CHECKS = {
    "revenue": "分開查價格、出貨量、併購及業務範圍，確認收入來源是否改變。",
    "gross_margin": "核對同產品毛利率、產品組合及原料成本，查同業是否同步轉折。",
    "opex": "分開核對重組、減損、訴訟等一次性支出及經常性費用。",
    "tax_rate": "核對一次性稅額抵減、遞延所得稅及區域獲利組合。",
}


@dataclass
class Observation:
    sample: econ.Sample
    continued: dict
    ratios: dict

    @classmethod
    def from_sample(cls, sample):
        x = sample.scales
        y = sec.changes(sample.season.target, sample.season.base)
        states = sec.persistence(x, y)
        ratios = {k: min(D(2), y[k] / x[k]) for k in sec.PARENTS if states[k] and abs(x[k]) >= D(".005")}
        return cls(sample, states, ratios)

    def eligible(self, key):
        return self.continued[key] is not None and all(self.continued[p] for p in sec.PARENTS[key])


def estimate(key, own, peers):
    """Smooth only identifiable events. No ratios or probabilities are invented for an empty history."""
    local = [r for r in own if r.eligible(key)]
    other = [r.continued[key] for r in peers if r.eligible(key)]
    n, k = len(local), sum(r.continued[key] for r in local)
    prob = None
    if n + len(other) >= 3:
        if other:
            prior = D(1 + sum(other)) / (2 + len(other))
            prob = (k + 4 * prior) / (n + 4)
        else:
            prob = D(k + 1) / (n + 2)
    ratios = [r.ratios[key] for r in local if key in r.ratios]
    count = len(ratios)
    multiplier = (4 + count * median(ratios)) / (4 + count) if ratios else D(1)
    return {
        "n": n,
        "k": k,
        "peer_n": len(other),
        "peer_k": sum(other),
        "probability": prob,
        "ratios": count,
        "multiplier": multiplier,
    }


def boundary(values, floor):
    center = median(values)
    radius = max(floor, D("4.4478") * median(abs(x - center) for x in values))
    return center, radius


def regime(key, own, industry, cutoff):
    """Use filed observations only. Company and industry changes are warnings, never causal labels."""
    values = [r.sample.scales[key] for r in own if key in r.sample.scales]
    flags = []
    floor = FLOORS[key]
    center, radius = boundary(values, floor) if len(values) >= 3 else (None, None)
    if len(values) >= 5:
        old, band = boundary(values[:-2], floor)
        if min(values[-2:]) > old + band or max(values[-2:]) < old - band:
            flags.append("issuer_shift")
    # Each peer gets one vote in each window, independent of its filing frequency.
    latest, earlier = {}, {}
    for r in industry:
        if key not in r.sample.scales:
            continue
        age = (cutoff - r.sample.season.target.filed).days
        if 0 < age <= 900:
            bucket = latest if age <= 450 else earlier
            bucket[r.sample.issuer] = r.sample.scales[key]
    overlap = sorted(latest.keys() & earlier.keys())
    if len(overlap) >= 3 and abs(median(latest[i] - earlier[i] for i in overlap)) > floor:
        flags.append("industry_shift")
    return center, radius, flags, len(overlap)


class Profile:
    """One point-in-time information set. Indexes used for scoring are restricted to earlier labels."""

    def __init__(self, observations, issuer, industry, cutoff):
        rows = [(i, r) for i, r in enumerate(observations) if r.sample.season.target.filed < cutoff]
        own = [r for _, r in rows if r.sample.issuer == issuer]
        peers = [r for _, r in rows if r.sample.issuer != issuer]
        group = [r for r in peers if r.sample.industry == industry]
        self.local = [i for i, r in rows if r.sample.issuer == issuer]
        self.statistics = {k: estimate(k, own, peers) for k in sec.PARENTS}
        self.regimes = {k: regime(k, own, group, cutoff) for k in seq.DRIVERS}

    def transform(self, signals, detect):
        adjusted, nodes = {}, {}
        for k, value in signals.items():
            center, radius, flags, n = self.regimes[k]
            reasons = flags.copy() if detect else []
            if detect and center is not None and abs(value - center) > radius:
                reasons.append("event_outlier")
                # Retain half the excess instead of treating an unusual observation as an error.
                edge = center + (radius if value > center else -radius)
                # A trim cannot reverse the reported direction or manufacture movement at zero.
                if value * edge <= 0:
                    edge = D(0)
                value = (value + edge) / 2
            adjusted[k] = value
            item = self.statistics.get(k, {}).copy()
            if k in sec.PARENTS and (not signals[k] or any(not signals.get(p) for p in sec.PARENTS[k])):
                item["probability"] = None
            nodes[k] = dict(
                **item,
                signal=signals[k],
                direction=(signals[k] > 0) - (signals[k] < 0),
                adjusted=value,
                flags=reasons,
                center=center,
                radius=radius,
                industry_pairs=n,
                check=CHECKS[k] if reasons else None,
            )
        return adjusted, nodes


def weights(losses, profile, flagged):
    """Earlier, matched-mask forecast losses per dollar of base sales per share."""
    past = [losses[i] for i in profile.local if losses[i] is not None]
    # Three pseudo-observations per expert at the common pooled error rate.
    common = sum((sum(x.values()) for x in past), D(0)) / max(1, len(past) * len(PRIOR))
    scores = {k: (sum(x[k] for x in past) + 3 * common) / (len(past) + 3) for k in PRIOR}
    raw = {k: prior / (scores[k] + D(".005")) ** 2 for k, prior in PRIOR.items()}
    if flagged:
        raw["history"] /= 4
    return {k: x / sum(raw.values()) for k, x in raw.items()}, scores, len(past)


def project(base, signals, changes, beta, profile, losses, *, detect=True):
    """All experts share the same mask. Blend driver deltas, then recompute one coherent statement."""
    x, nodes = profile.transform(signals, detect)
    elastic = x.copy()
    if "opex" in x:
        # V24 uses the observed dollar change. The two alternatives rescale by prior-year sales.
        elastic["opex"] = changes["opex"] * (x["opex"] / signals["opex"] if signals["opex"] else 1)
    elif "revenue" in x:
        elastic["opex"] = active.observe(base, "opex") * beta * x["revenue"]
    carry, historical = x.copy(), x.copy()
    for k in sec.PARENTS:
        if k not in x:
            continue
        prob = nodes[k]["probability"]
        if prob is not None:
            if k == "gross_margin":
                parent = nodes.get("revenue", {}).get("probability")
                if parent is None:
                    continue
                prob *= parent
            historical[k] *= prob * nodes[k]["multiplier"]
        if k == "opex":
            carry[k] *= base.revenue
            historical[k] *= base.revenue
    if "revenue" in historical and "opex" not in historical:
        historical["opex"] = active.observe(base, "opex") * beta * historical["revenue"]
    deltas = {"elasticity": elastic, "carry": carry, "history": historical}
    candidates = {k: seq.model(base, delta) for k, delta in deltas.items()}
    flagged = any(item["flags"] for item in nodes.values())
    w, scores, n = weights(losses, profile, flagged)
    # Do not silently impute a missing tax signal or fabricate an invalid income statement.
    valid = {k: value for k, value in w.items() if candidates[k] is not None}
    if not valid:
        return None
    w = {k: (valid.get(k, D(0)) / sum(valid.values())) for k in w}
    blend = {
        k: sum(w[j] * delta.get(k, D(0)) for j, delta in deltas.items())
        for k in seq.DRIVERS
        if any(k in delta for delta in deltas.values())
    }
    inputs = seq.model(base, blend)
    if inputs is None:
        return None
    return {
        "inputs": inputs,
        "candidates": candidates,
        "weights": w,
        "losses": scores,
        "support": n,
        "nodes": nodes,
    }


def audit(result):
    def numbers(d):
        return {k: fmt(x) if isinstance(x, D) else x for k, x in d.items()}

    return {
        "weights": numbers(result["weights"]),
        "losses": numbers(result["losses"]),
        "support": result["support"],
        "eps": {k: fmt(seq.eps(m)) if m else None for k, m in result["candidates"].items()},
        "nodes": {k: numbers(item) for k, item in result["nodes"].items()},
    }


def eps(inputs):
    """Historical inner loop, avoiding full statement serialization."""
    op = inputs["revenue"] * inputs["gross_margin"] - inputs["opex"]
    return (op * (1 - inputs["tax_rate"]) + inputs["other_after_tax"]) / inputs["diluted_shares"]


class Replay:
    def __init__(self, samples, issuer, industry, cutoff):
        if any(s.season.target.filed >= cutoff for s in samples):
            raise ValueError("Training includes a label unavailable at the cutoff")
        self.rows = sorted(samples, key=lambda s: (s.event.filed, s.issuer, s.event.end))
        self.issuer, self.industry = issuer, industry
        observed = [Observation.from_sample(s) for s in self.rows]
        self.observations = {id(r.sample): r for r in observed}
        self.points = {}
        self.current = Profile(observed, issuer, industry, cutoff)
        self.profiles = [Profile(observed, s.issuer, s.industry, s.event.filed) for s in self.rows]
        self.cache = {}

    def simulate(self, keys, detect=True):
        """Walk forward twice: train each expert, then use only *previous* losses to weight it."""
        key = (tuple(k for k in seq.DRIVERS if k in keys), detect)
        if key in self.cache:
            return self.cache[key]
        losses, errors, points = [], [], []
        for s, profile in zip(self.rows, self.profiles):
            result = None
            if all(k in s.scales for k in key[0]):
                result = project(
                    s.season.base,
                    {k: s.scales[k] for k in key[0]},
                    {k: s.season.changes[k] for k in key[0]},
                    s.beta,
                    profile,
                    losses,
                    detect=detect,
                )
            if result is None:
                losses.append(None)
                errors.append(None)
                points.append(None)
                continue
            scale, actual = econ.scale(s.season.base), s.season.target.eps

            def error(inputs, actual=actual, scale=scale):
                return abs(eps(inputs) - actual) / scale

            points.append(D(fmt(eps(result["inputs"]))))
            errors.append(error(result["inputs"]))
            losses.append(
                {
                    k: min(D(".1"), error(inputs)) if inputs else D(".1")
                    for k, inputs in result["candidates"].items()
                }
            )
        self.points[key] = points
        self.cache[key] = losses, errors
        return losses, errors

    def predictions(self, keys):
        self.simulate(keys)
        return self.points[tuple(k for k in seq.DRIVERS if k in keys), True]

    def predict(self, base, prev_sales, changes, beta, *, detect=True):
        losses, _ = self.simulate(changes, detect)
        return project(
            base,
            seq.scaled(changes, prev_sales),
            changes,
            beta,
            self.current,
            losses,
            detect=detect,
        )
