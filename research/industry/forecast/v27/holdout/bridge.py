"""Exploratory accounting of realized errors, using the immutable active forecast and resolver."""

import argparse
from collections import Counter
from decimal import Decimal as D
from statistics import mean

from research_app.causal_bridge import accounting
from research_app.sec_quarters import Quarter

from ..lock import active, checked, digest, fmt, old
from .experiment import LOCK, load_inputs, pool
from .prepare import HERE, persist
from .unseal import OUTCOMES, RESULTS

FILE = HERE / "bridge.json"


def build():
    forecasts, labels = checked(old.read(LOCK)), checked(old.read(OUTCOMES))
    results = old.read(RESULTS)
    if digest(forecasts) != results["lock"] or digest(labels) != results["labels"]:
        raise ValueError("Different forecast or outcome panel")
    inputs = load_inputs()
    peers = pool()
    details = {}
    for k, row in results["cases"].items():
        req = active.Request(strategy="v27", adoption="adaptive", snapshot=inputs[k], pool=peers)
        book = req.snapshot
        f = active.predict(req, book.quarters[-1].published)
        if digest(f) != forecasts[k]["trace"]["adaptive"]:
            raise ValueError("Forecast changed for " + k)
        target = Quarter.model_validate(labels[k]["quarter"])
        resolved = active.resolve(f, book.model_copy(update={"quarters": [*book.quarters, target]}))
        for key, node in row["nodes"].items():
            if any(
                resolved["continuation"][key][field] != node[field]
                for field in ("eligible", "continued", "brier")
            ):
                raise ValueError("Different production Brier score")
        if resolved["verdict_hit"] != row["hits"]["adaptive"]:
            raise ValueError("Different direction score")
        bridge = accounting(dict(id=k, forecast=f, actual=resolved))
        terms = {
            key: D(amount) - D(bridge["forecast"]["parts"][key])
            for key, amount in bridge["actual"]["parts"].items()
        }
        gap = target.eps - D(forecasts[k]["eps"]["adaptive"])
        if sum(terms.values()) != gap or abs(gap) != D(row["errors"]["adaptive"]):
            raise ValueError("Unreconciled EPS error " + k)
        details[k] = {
            "actual_minus_estimate": fmt(gap),
            "parts": {key: fmt(v) for key, v in terms.items()},
            "largest": max(terms, key=lambda key: abs(terms[key])),
        }
    return {
        "scores": digest(results),
        "largest": dict(Counter(r["largest"] for r in details.values())),
        "mean_absolute_component": {
            k: fmt(mean(abs(D(r["parts"][k])) for r in details.values()))
            for k in ("sales", "margin", "expense", "other")
        },
        "cases": details,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["save", "verify"])
    args = parser.parse_args()
    result = build()
    if args.action == "save":
        persist(FILE, result)
    elif result != old.read(FILE):
        raise ValueError("Changed residuals")
    print(result["largest"], result["mean_absolute_component"])
