"""Fixed-assignment paired scoring. Missing targets consume their original allocation."""

import argparse
from collections import Counter
from decimal import Decimal as D
from math import comb
from statistics import mean

from ..holdout.prepare import persist
from ..lock import checked, digest, fmt, old, previous
from .data import HERE, PANELS
from .freeze import assign, frozen
from .outcomes import validate


def random_maximum(errors, available, used):
    """Expected largest matched loss under uniform sampling of K among eligible issuers.

    For each possible maximum, some issuers must be queried, others must be skipped.
    Unmatched issuers are unconstrained but still occupy places in the lottery.
    """
    m = len(available)
    denominator = comb(m, used)
    cumulative = 0
    numerator = D(0)
    for x in sorted({v for pair in errors.values() for v in pair}):
        required = {k for k, (a, _) in errors.items() if a > x}
        forbidden = {k for k, (_, b) in errors.items() if b > x} & available
        if not required <= available or required & forbidden or len(required) > used:
            continue
        count = comb(m - len(required) - len(forbidden), used - len(required))
        numerator += x * (count - cumulative)
        cumulative = count
    if cumulative != denominator:
        raise ValueError("Incomplete random distribution")
    return numerator / denominator


def difference(cards, errors, choices):
    a, b = choices["reserve"], choices["gain"]
    changes = {}
    for k, (before, after) in errors.items():
        changes[k] = (after - before) * (int(k in a) - int(k in b))
    paired = previous.paired([(cards[k]["cik"], v) for k, v in changes.items()])
    paired.update(
        better=sum(x < 0 for x in changes.values()),
        same=sum(x == 0 for x in changes.values()),
        worse=sum(x > 0 for x in changes.values()),
        added=sorted(a.keys() - b.keys()),
        removed=sorted(b.keys() - a.keys()),
    )
    if len(changes) > 1:
        leave = {k: (sum(changes.values()) - v) / (len(changes) - 1) for k, v in changes.items()}
        paired["omit_one"] = dict(
            minimum=fmt(min(leave.values())),
            maximum=fmt(max(leave.values())),
            remove_for_min=min(leave, key=leave.get),
            remove_for_max=max(leave, key=leave.get),
        )
    return paired


def summarize(cards, forecasts, menu, errors):
    eligible = {k for k, f in forecasts.items() if f is not None}
    choices = menu["allocation"]
    used = menu["used"]
    if len(eligible) != menu["eligible"] or any(
        len(c) != used or not c.keys() <= eligible for c in choices.values()
    ):
        raise ValueError("Budget or eligibility mismatch")
    results = {}
    for policy, chosen in choices.items():
        values = [pair[int(k in chosen)] for k, pair in errors.items()]
        results[policy] = dict(
            mae=fmt(mean(values)),
            worst=fmt(max(values)),
            scored_extras=len(chosen.keys() & errors.keys()),
            failed=sum(not forecasts[k]["applied"] for k in chosen),
        )
    p = D(used) / len(eligible) if eligible else D(0)
    expected = mean(a + p * (b - a) if k in eligible else a for k, (a, b) in errors.items())
    results["random"] = dict(
        mae=fmt(expected),
        worst=fmt(random_maximum(errors, eligible, used)),
        scored_extras=fmt(p * len(eligible & errors.keys())),
        failed=fmt(p * sum(not forecasts[k]["applied"] for k in eligible)),
    )
    return dict(
        requested=menu["requested"],
        extras=used,
        queries=len(cards) + used,
        methods=results,
        reserve_minus_gain=difference(cards, errors, choices),
    )


def score(plan, forecasts, actual):
    cards = checked(plan)
    extra = checked(forecasts)
    if forecasts["plan"] != digest(plan) or plan["menus"] != assign(cards) or extra.keys() != cards.keys():
        raise ValueError("Invalid forecast plan")
    if not actual or not actual.keys() <= cards.keys():
        raise ValueError("No matched targets or unknown issuer")
    rows, errors = {}, {}
    for ticker, card in cards.items():
        followup = extra[ticker]
        if bool(card["candidates"]) != (followup is not None) or (
            followup and followup["driver"] != card["candidates"][0]["driver"]
        ):
            raise ValueError("Changed question")
        if ticker not in actual:
            continue
        y = actual[ticker]
        anchor = D(card["anchor_eps"])
        updated = D(followup["eps"]) if followup else anchor
        if followup and not followup["applied"] and updated != anchor:
            raise ValueError("Unsuccessful check changed EPS")
        before, after = abs(anchor - y), abs(updated - y)
        errors[ticker] = (before, after)
        rows[ticker] = dict(
            actual=fmt(y),
            anchor_error=fmt(before),
            followup_error=fmt(after),
            benefit=fmt(before - after),
            driver=followup and followup["driver"],
        )
    by_budget = {k: summarize(cards, extra, m, errors) for k, m in plan["menus"].items()}
    return dict(
        allocated_population=len(cards),
        matched=len(rows),
        missing=sorted(cards.keys() - actual.keys()),
        drivers=dict(Counter(r["driver"] for r in rows.values())),
        budgets=by_budget,
        cases=rows,
    )


def build(panel):
    plan, forecasts = frozen(panel)
    labels = old.read(HERE / panel / "outcomes.json")
    actual = validate(panel, forecasts, labels)
    return dict(forecast=digest(forecasts), labels=digest(labels), **score(plan, forecasts, actual))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("action", choices=["save", "verify"])
    args = parser.parse_args()
    path = HERE / args.panel / "results.json"
    results = build(args.panel)
    if args.action == "save":
        persist(path, results)
    elif results != old.read(path):
        raise ValueError("Scoring changed")
    print(args.panel, results["matched"], results["missing"], results["budgets"]["50"])
