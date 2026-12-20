"""Historical diagnostics only. No December 2026 targets are scored here."""

from statistics import mean

from research.hypogen2.tw_earnings.replay import encode
from research_app import driver_search as ds
from research_app.tw_earnings import sign, ym

from .freeze import month, prepare, source

# These reference labels are read only by the evaluator, never by model code.
LABELS = {
    "Net Sales": ["Average Purchase", "Customer Numbers"],
    "既存店 売上高": ["客単価", "客数"],
    "PAX REVENUE": ["RPK", "YIELD (NT$/RPK)"],
    "CGO REVENUE": ["FTK", "YIELD (NT$/FTK)"],
}


def score_one(t, target, idx):
    rows, ahead = prepare(t)
    # Slice before searching for relationships, including all distractor rows.
    end = idx - ahead + 1
    hist = {k: x[:end] for k, x in rows.items()}
    out = ds.predict(hist, target, t["basis"], ahead)
    actual = {
        k: ds.growth(ds.rates(x[: idx + 1], t["basis"])[-1]) for k, x in rows.items()
    }
    terms = LABELS[target]
    matched = bool(
        out["fits"]
        and out["fits"][0]["terms"] == terms
        and out["fits"][0]["operator"] == "product"
    )
    expected = {k: sign(actual[k]) for k in terms}
    test = out["test"]["scenarios"]
    # Also compare blind to names and order, and without every alternative for one driver.
    keys = {k: f"r{j:02}" for j, k in enumerate(reversed(hist))}
    blind = ds.discover(
        {keys[k]: x for k, x in reversed(list(hist.items()))}, keys[target], t["basis"]
    )
    blind_ok = bool(blind and blind[0]["terms"] == sorted(keys[k] for k in terms))
    # Remove the shared yield when there is also a load × capacity path.
    missing = terms[-1]
    reduced = ds.discover(
        {k: x for k, x in hist.items() if k != missing}, target, t["basis"]
    )
    lag = {k: ds.direction(ds.rates(hist[k], t["basis"])[-1]) for k in terms}
    return {
        "target": target,
        "month": ym(month(t["first"]) + idx),
        "last_seen": ym(month(t["first"]) + end - 1),
        "found": matched,
        "blind": blind_ok,
        "abstained_after_removal": not reduced,
        "target_pct": actual[target],
        "forecast_pct": out["forecast_pct"],
        "direct_pct": out["direct_pct"],
        "last_pct": out["last_pct"],
        "factor_actual": expected,
        "factor_forecast": test[0]["directions"] if test else None,
        "pair_hit": matched and test[0]["directions"] == expected,
        "direction_hit": out["forecast_pct"] is not None
        and sign(out["forecast_pct"]) == sign(actual[target]),
        "previous_pair_hit": lag == expected,
        "previous_direction_hit": sign(out["last_pct"]) == sign(actual[target]),
        "candidate_coverage": any(w["directions"] == expected for w in test),
    }


def stats(rows):
    n = len(rows)
    valid = [r for r in rows if r["forecast_pct"] is not None]
    errors = {
        k: round(mean(abs(r[k] - r["target_pct"]) for r in valid), 4) if valid else None
        for k in ("forecast_pct", "direct_pct", "last_pct")
    }
    by_direction = {}
    for d, label in ((1, "up"), (0, "flat"), (-1, "down")):
        group = [r for r in rows if sign(r["target_pct"]) == d]
        by_direction[label] = {
            "n": len(group),
            "hits": sum(r["direction_hit"] for r in group),
        }
    return {
        "n": n,
        "predicted": len(valid),
        "mae_pp": errors,
        "always_up_hits": sum(r["target_pct"] > 0 for r in rows),
        "both_up_hits": sum(
            all(d == 1 for d in r["factor_actual"].values()) for r in rows
        ),
        "by_actual_direction": by_direction,
        **{
            k: sum(r[k] for r in rows)
            for k in (
                "found",
                "blind",
                "abstained_after_removal",
                "direction_hit",
                "previous_direction_hit",
                "pair_hit",
                "previous_pair_hit",
                "candidate_coverage",
            )
        },
    }


def evaluate():
    data = source()
    records = []
    for t in data["tables"]:
        rows, _ = prepare(t)
        for target in t["targets"]:
            for idx in range(month("2026-01") - month(t["first"]), len(rows[target])):
                records.append(score_one(t, target, idx))
    # A failure already known before development. Only measure set coverage conditionally.
    prior, actual = data["releases"][:2]
    direction = ds.interpret(ds.Excerpt(text=prior["text"], total_pct=1))
    facts = {k: v["direction"] for k, v in ds.movements(actual["text"]).items()}
    roles = direction["test"]["scenarios"]
    return {
        "aggregate": stats(records),
        "by_metric": {
            k: stats([r for r in records if r["target"] == k]) for k in LABELS
        },
        "known_failure": {
            "condition": "positive quarterly sales growth, magnitude unspecified",
            "period": actual["period"],
            "lead": roles[0]["directions"],
            "actual": facts,
            "in_set": any(w["directions"] == facts for w in roles),
        },
        "records": records,
    }


if __name__ == "__main__":
    print(encode(evaluate()), end="")
