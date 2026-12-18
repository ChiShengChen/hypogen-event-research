"""Score identical issuer sets. Charge every extra attempt and every executed rethink, including unmatched cases."""

import argparse
from collections import Counter
from decimal import Decimal as D
from statistics import mean

from ..holdout.prepare import persist
from ..lock import checked, digest, fmt, old
from ..stopping.score import contrast
from .data import PANELS, folder
from .freeze import PRIMARY, frozen
from .outcomes import validate


def trace(rows, path):
    completed = {k: [] for k in rows}
    for k, field, applied in path["asks"]:
        state = completed[k]
        if (
            field not in ("gross_margin", "tax_rate", "opex")
            or len(state) >= 2
            or any(old_field == field or not ok for old_field, ok in state)
        ):
            raise ValueError("Ineligible paid check")
        state.append((field, applied))
    for k, w in path["rethink"].items():
        state = completed[k]
        if (
            len(state) > 1
            or (state and not state[-1][1])
            or w not in (("0.25", "0.75") if state else ("0.5", "0.75"))
        ):
            raise ValueError("Invalid rethink action")
    return completed


def evaluate(rows, actual, path, code, spec):
    states = trace(rows, path)
    if len(path["asks"]) > spec["cap"]:
        raise ValueError("Overspent")
    n = len(rows)
    asks = path["asks"]
    revised = path["rethink"]
    paid = D(spec["ask_cost"]) * len(asks) + D(spec["rethink_cost"]) * len(revised)
    price = paid / n
    losses = {k: abs(D(rows[k]["eps"][code]) - y) for k, y in actual.items()}
    mae = mean(losses.values())
    summary = dict(
        extra=len(asks),
        total=n + len(asks),
        failed=sum(not ok for _, _, ok in asks),
        unmatched_asks=sum(k not in actual for k, _, _ in asks),
        rethink=len(revised),
        unmatched_rethinks=sum(k not in actual for k in revised),
        revenue_rethinks=sum(not states[k] for k in revised),
        weights=dict(Counter(revised.values())),
        mae=fmt(mae),
        cost=fmt(price),
        adjusted=fmt(mae + price),
    )
    return summary, losses, price


def diagnostics(cards, rows, path, actual):
    states = trace(rows, path)
    rethink = {"revenue": {}, "after_first": {}}
    questions = {}
    for k, item in rows.items():
        action = item["decision"]
        if action["action"] == "rethink":
            if path["rethink"].get(k) != action["candidate"]["weight"]:
                raise ValueError("Rethink mismatch")
            group = "after_first" if states[k] else "revenue"
            if k in actual:
                y = actual[k]
                rethink[group][k] = abs(D(action["eps"]) - y) - abs(D(action["before_eps"]) - y)
        if item["runner"]:
            a, b = item["runner"]["chosen"], item["runner"]["runner_up"]
            if (
                not states[k]
                or states[k][0] != (a["driver"], True)
                or b["driver"] != cards[k]["candidates"][1]["driver"]
            ):
                raise ValueError("Runner-up changed")
            if k in actual:
                y = actual[k]
                questions[k] = abs(D(a["eps"]) - y) - abs(D(b["eps"]) - y)
    return dict(
        rethink_vs_keep={name: contrast(cards, v) for name, v in rethink.items()},
        first_vs_runner=contrast(cards, questions),
        question_deltas={k: fmt(v) for k, v in questions.items()},
    )


def score(lock, forecast, actual):
    cards = checked(lock)
    rows = checked(forecast)
    if (
        forecast["plan"] != digest(lock)
        or rows.keys() != cards.keys()
        or not actual
        or not actual.keys() <= cards.keys()
    ):
        raise ValueError("Invalid forecast cohort")
    trials = {}
    for name, spec in forecast["trials"].items():
        methods, errors, costs = {}, {}, {}
        for mode, code in spec["methods"].items():
            path = forecast["paths"][code]
            methods[mode], errors[mode], costs[mode] = evaluate(rows, actual, path, code, spec)
        if "equal" in methods and methods["joint"]["extra"] != methods["equal"]["extra"]:
            raise ValueError("Unequal paid comparison")
        comparisons = {}
        for mode in methods:
            if mode == "joint":
                continue
            differences = {k: errors["joint"][k] - errors[mode][k] for k in actual}
            comparisons["joint_minus_" + mode] = contrast(
                cards, differences, costs["joint"] - costs[mode], interval=name == PRIMARY
            )
        trials[name] = dict(methods=methods, comparisons=comparisons)
        if name == PRIMARY:
            paired = {
                k: dict(
                    actual=fmt(y),
                    v278_error=fmt(errors["v278"][k]),
                    joint_error=fmt(errors["joint"][k]),
                    delta=fmt(errors["joint"][k] - errors["v278"][k]),
                )
                for k, y in actual.items()
            }
    primary = forecast["trials"][PRIMARY]["methods"]["joint"]
    path = forecast["paths"][primary]
    if [[s["issuer"], s["driver"], s["answer"]["applied"]] for s in forecast["steps"]] != path["asks"]:
        raise ValueError("Changed primary trajectory")
    if any(v["decision"]["eps"] != v["eps"][primary] for v in rows.values()):
        raise ValueError("Changed primary estimate")
    return dict(
        forecast=digest(forecast),
        n=len(rows),
        matched=len(actual),
        missing=sorted(rows.keys() - actual.keys()),
        trials=trials,
        diagnostics=diagnostics(cards, rows, path, actual),
        cases=paired,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    args = parser.parse_args()
    lock, forecast = frozen(args.panel)
    root = folder(args.panel)
    actual = validate(args.panel, forecast, old.read(root / "outcomes.json"))
    results = score(lock, forecast, actual)
    persist(root / "results.json", results)
    print(args.panel, len(actual), results["trials"][PRIMARY]["comparisons"]["joint_minus_v278"])
