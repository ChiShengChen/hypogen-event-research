"""Compare frozen policies on the same matched EPS targets. Charge every attempted extra once."""

import argparse
from decimal import Decimal as D
from statistics import mean

from ..holdout.prepare import persist
from ..lock import checked, digest, fmt, old, previous
from .data import HERE, PANELS
from .freeze import PRICES, PRIMARY, frozen
from .outcomes import validate


def ordered(rows, mode):
    steps = []
    for k, item in rows.items():
        path = item[mode] if mode == "adaptive" else [item[mode]] if item[mode] else []
        if len(path) > 2 or len({s["driver"] for s in path}) != len(path):
            raise ValueError("Duplicate or excess action")
        prior = item["anchor_eps"]
        for s in path:
            answer = s["answer"]
            if s["issuer"] != k or answer["driver"] != s["driver"] or s["before_eps"] != prior:
                raise ValueError("Unlinked action")
            if not answer["applied"] and (answer["eps"] != prior or s != path[-1]):
                raise ValueError("Failed check changed state")
            prior = answer["eps"]
            steps.append(s)
    steps.sort(key=lambda s: s["step"])
    if [s["step"] for s in steps] != list(range(1, len(steps) + 1)):
        raise ValueError("Nonsequential actions")
    return steps


def errors(rows, actual, steps):
    estimates = {k: row["anchor_eps"] for k, row in rows.items()}
    for s in steps:
        estimates[s["issuer"]] = s["answer"]["eps"]
    return {k: abs(D(estimates[k]) - y) for k, y in actual.items()}


def metrics(rows, actual, steps, price):
    values = errors(rows, actual, steps)
    mae = mean(values.values())
    n = len(rows)
    return dict(
        extra=len(steps),
        total=n + len(steps),
        distinct=len({s["issuer"] for s in steps}),
        failed=sum(not s["answer"]["applied"] for s in steps),
        unmatched_attempts=sum(s["issuer"] not in actual for s in steps),
        mae=fmt(mae),
        adjusted=fmt(mae + price * len(steps) / n),
    )


def contrast(cards, diffs, shift=D(0), *, interval=False):
    if not diffs:
        return None
    delta = mean(diffs.values())
    result = dict(
        n=len(diffs),
        better=sum(d < 0 for d in diffs.values()),
        worse=sum(d > 0 for d in diffs.values()),
        tied=sum(d == 0 for d in diffs.values()),
        mae_delta=fmt(delta),
        cost_delta=fmt(shift),
        adjusted_delta=fmt(delta + shift),
    )
    if interval:
        paired = previous.paired([(cards[k]["cik"], d) for k, d in diffs.items()])
        result["mae_ci95"] = paired["ci95"]
        result["adjusted_ci95"] = [fmt(D(str(v)) + shift) for v in paired["ci95"]]
        if len(diffs) > 1:
            largest = max(diffs, key=lambda k: abs(diffs[k]))
            omit = (sum(diffs.values()) - diffs[largest]) / (len(diffs) - 1)
            result["influence"] = dict(
                issuer=largest,
                change=fmt(diffs[largest]),
                omit_mae_delta=fmt(omit),
                omit_adjusted_delta=fmt(omit + shift),
            )
    return result


def compare(cards, rows, actual, a, b, price, *, interval=False):
    e1, e2 = errors(rows, actual, a), errors(rows, actual, b)
    return contrast(
        cards, {k: e1[k] - e2[k] for k in actual}, price * (len(a) - len(b)) / len(rows), interval=interval
    )


def questions(cards, rows, actual, primary):
    """Only compare questions for the same issuer at the same position in its paid prefix."""
    results = {}
    for rank, key in enumerate(("first", "second")):
        chosen = {
            s["issuer"]
            for s in primary
            if len(rows[s["issuer"]]["adaptive"]) > rank
            and rows[s["issuer"]]["adaptive"][rank]["step"] <= len(primary)
        }
        available = sorted(k for k in chosen if rows[k]["alternatives"].get(key))
        diffs, switches = {}, []
        for k in available:
            a = rows[k]["adaptive"][rank]["answer"]
            b = rows[k]["alternatives"][key]
            if a["driver"] != b["driver"]:
                switches.append(k)
            if k in actual:
                diffs[k] = abs(D(a["eps"]) - actual[k]) - abs(D(b["eps"]) - actual[k])
        results[key] = dict(
            attempts=len(chosen),
            comparable=len(available),
            switches=switches,
            chosen_minus_alternative=contrast(cards, diffs),
            changes={k: fmt(v) for k, v in diffs.items()},
        )
    return results


def score(plan, forecast, actual):
    cards, rows = checked(plan), checked(forecast)
    if (
        forecast["plan"] != digest(plan)
        or cards.keys() != rows.keys()
        or not actual
        or not actual.keys() <= rows.keys()
    ):
        raise ValueError("Invalid cohort or forecast plan")
    paths = {mode: ordered(rows, mode) for mode in ("gain", "adaptive")}
    summary = {}
    for pct, menu in forecast["policies"].items():

        def prefix(mode, key, selections=menu):
            item = selections[mode][key]
            path = paths[mode][: item["used"]]
            if item["used"] != len(path) or len(path) > item["cap"] or digest(path) != item["path"]:
                raise ValueError("Changed prefix")
            return path

        fixed, forced = (prefix(mode, "forced") for mode in paths)
        scores = {}
        for price in PRICES:
            rate = D(price)
            stop, adaptive = (prefix(mode, price) for mode in paths)
            methods = dict(revenue=[], gain=fixed, stop=stop, forced_adaptive=forced, adaptive=adaptive)
            if len(adaptive) <= len(fixed):
                methods["equal_gain"] = fixed[: len(adaptive)]
            primary = pct == "100" and price == PRIMARY
            pairs = [
                ("adaptive", "gain"),
                ("stop", "gain"),
                ("adaptive", "forced_adaptive"),
                ("adaptive", "stop"),
                ("adaptive", "revenue"),
            ]
            if "equal_gain" in methods:
                pairs.append(("adaptive", "equal_gain"))
            scores[price] = dict(
                methods={k: metrics(rows, actual, steps, rate) for k, steps in methods.items()},
                comparisons={
                    a + "_minus_" + b: compare(
                        cards, rows, actual, methods[a], methods[b], rate, interval=primary
                    )
                    for a, b in pairs
                },
            )
        summary[pct] = scores
    length = summary["100"][PRIMARY]["methods"]["adaptive"]["extra"]
    primary = paths["adaptive"][:length]
    e1, e2 = (errors(rows, actual, path) for path in (primary, paths["gain"]))
    cases = {
        k: dict(
            actual=fmt(y), adaptive_error=fmt(e1[k]), gain_error=fmt(e2[k]), difference=fmt(e1[k] - e2[k])
        )
        for k, y in actual.items()
    }
    return dict(
        forecast=digest(forecast),
        n=len(rows),
        matched=len(actual),
        missing=sorted(rows.keys() - actual.keys()),
        budgets=summary,
        questions=questions(cards, rows, actual, primary),
        cases=cases,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    args = parser.parse_args()
    plan, forecasts = frozen(args.panel)
    folder = HERE / args.panel
    verified = validate(args.panel, forecasts, old.read(folder / "outcomes.json"))
    result = score(plan, forecasts, verified)
    persist(folder / "results.json", result)
    print(
        args.panel, result["matched"], result["budgets"]["100"][PRIMARY]["comparisons"]["adaptive_minus_gain"]
    )
