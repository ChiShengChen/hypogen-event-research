"""Exploratory after scoring. Separate reweighting a known signal from reading a new one."""

from decimal import Decimal as D
from statistics import mean

from ..holdout.prepare import persist
from ..lock import checked, digest, fmt, old
from .data import HERE, PANELS
from .freeze import PRIMARY
from .outcomes import validate
from .score import contrast, ordered


def control(first):
    """A second half step toward the first full proposal. No second answer enters this estimate."""
    answer = first["answer"]
    if not answer["applied"]:
        raise ValueError("Revisit without a successful paid prefix")
    return (D(answer["eps"]) + D(answer["full_eps"])) / 2


def describe(panel):
    folder = HERE / panel
    plan = old.read(folder / "allocation.json")
    forecast = old.read(folder / "forecasts.json")
    actual = validate(panel, forecast, old.read(folder / "outcomes.json"))
    cards = checked(plan)
    if forecast["plan"] != digest(plan):
        raise ValueError("Changed allocation")
    rows = checked(forecast)
    policy = forecast["policies"]["100"]["adaptive"][PRIMARY]
    path = ordered(rows, "adaptive")[: policy["used"]]
    if digest(path) != policy["path"]:
        raise ValueError("Changed policy prefix")

    # An issuer is retired upon the second attempt regardless of outcome. Other bids never
    # depend on it. The control keeps that slot empty, and cannot allocate the saving elsewhere.
    paid, reuse, once = {}, {}, {}
    details = {}
    for k, row in rows.items():
        stages = [s for s in row["adaptive"] if s["step"] <= len(path)]
        first = D(stages[0]["answer"]["eps"] if stages else row["anchor_eps"])
        once[k] = first
        reuse[k] = control(stages[0]) if len(stages) == 2 else first
        paid[k] = D(stages[1]["answer"]["eps"]) if len(stages) == 2 else first
        if len(stages) == 2:
            details[k] = dict(
                prefix=stages[0]["driver"],
                second=stages[1]["driver"],
                once=fmt(first),
                reuse=fmt(reuse[k]),
                paid=fmt(paid[k]),
                actual=fmt(actual[k]) if k in actual else None,
            )

    cost = D(PRIMARY)
    extra = len(path) - len(details)
    errors = {
        name: {k: abs(values[k] - y) for k, y in actual.items()}
        for name, values in (("once", once), ("reuse", reuse), ("paid", paid))
    }
    totals = {}
    for name, values in errors.items():
        attempts = len(path) if name == "paid" else extra
        mae = mean(values.values())
        totals[name] = dict(extra=attempts, mae=fmt(mae), adjusted=fmt(mae + cost * attempts / len(cards)))

    def difference(a, b):
        diff = {k: errors[a][k] - errors[b][k] for k in actual}
        shift = cost * (totals[a]["extra"] - totals[b]["extra"]) / len(cards)
        return contrast(cards, diff, shift, interval=True)

    return dict(
        status="post_hoc_fixed_slots",
        forecast=digest(forecast),
        precision="published_eps",
        n=len(rows),
        matched=len(actual),
        revisited=len(details),
        methods=totals,
        paid_minus_reuse=difference("paid", "reuse"),
        reuse_minus_once=difference("reuse", "once"),
        cases=details,
    )


if __name__ == "__main__":
    for name in PANELS:
        result = describe(name)
        persist(HERE / name / "reuse.json", result)
        print(name, result["methods"], result["paid_minus_reuse"], result["reuse_minus_once"]["mae_delta"])
