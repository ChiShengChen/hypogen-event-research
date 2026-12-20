"""Post hoc concentration checks and a fully enumerated dependence model."""

from itertools import product
from statistics import mean

from research_app.research_loop import Finding, update


def sensitivity(rows, cases):
    eligible = []
    for r in rows:
        f = r["forecast"]
        if f["loss"]["direct"] is None or f["loss"]["assisted"] is None:
            continue
        base = cases[r["id"]]["history"]["2025Q2"]["level"]["R"]
        eligible.append((base, f["loss"]["direct"], f["loss"]["assisted"]))
    if not eligible:
        return {}

    def summarize(group):
        if not group:
            return {"n": 0}
        return {
            "n": len(group),
            "direct": mean(x for _, x, y in group),
            "assisted": mean(y for _, x, y in group),
            "gain": mean(x - y for _, x, y in group),
        }

    weights = sum(b for b, x, y in eligible)
    gains = sorted([x - y for b, x, y in eligible], reverse=True)
    return {
        "below_5m": summarize([v for v in eligible if v[0] < 5]),
        "at_least_5m": summarize([v for v in eligible if v[0] >= 5]),
        "omit_top_three": mean(gains[3:]) if len(gains) > 3 else None,
        "revenue_weighted_gain": sum(b * (x - y) for b, x, y in eligible) / weights,
        "largest_share_net": gains[0] / sum(gains) if sum(gains) > 0 else None,
    }


def dependence():
    """Enumerate three independent 75% reliable reports, repeating the first four times."""
    brier = {"grouped": 0.0, "count_all": 0.0}
    worst = 0.0
    examples = 0
    for observations in product(("up", "down"), repeat=3):
        odds = []
        for truth in ("up", "down"):
            p = 0.5
            for x in observations:
                p *= 0.75 if x == truth else 0.25
            odds.append(p)
        posterior = odds[0] / sum(odds)
        for mode in brier:
            findings = [
                Finding(
                    "driver",
                    str(i) if mode == "grouped" else f"{i}.{j}",
                    f"quote{i}.{j}",
                    x,
                )
                for i, x in enumerate(observations)
                for j in range(4 if i == 0 else 1)
            ]
            predicted = update(0.5, "up", findings)["score"]
            if mode == "grouped":
                worst = max(worst, abs(predicted - posterior))
            brier[mode] += odds[0] * (1 - predicted) ** 2 + odds[1] * predicted**2
        examples += 1
    return {
        "patterns": examples,
        "brier": brier,
        "max_posterior_error": round(worst, 12),
    }


def cross_document(cases):
    """Exploratory direction agreement, not a second independent causal label."""
    from collections import Counter

    from research_app.research_archive import same, tokens
    from research_app.research_loop import (
        Idea,
        assessment,
        dated,
        investigate,
        scope_limit,
    )

    rows = []
    for c in cases:
        reports = [r for r in c["passages"] if r["kind"] == "report"]
        releases = [r for r in c["passages"] if r["kind"] == "release"]
        if not reports or not releases:
            continue
        restricted = {"cik": c["cik"], "history": c["history"], "passages": reports}
        selected = {
            k: investigate(restricted, adaptive=k == "adaptive")
            for k in ("adaptive", "fixed")
        }
        held = [
            dated(x, c)
            for x in releases
            if not scope_limit(x)
            and not any(same(tokens(x["quote"]), tokens(y["quote"])) for y in reports)
        ]
        row = {"cik": c["cik"], "release_ids": [x["id"] for x in held]}
        for k, r in selected.items():
            lead = r["lead"]
            status = "defer"
            if lead:
                attrs = r["hypotheses"][lead]
                idea = Idea(
                    attrs["driver"],
                    attrs["sign"],
                    attrs["via"],
                    attrs["question"],
                    attrs["test"],
                )
                status = assessment([idea], held)[lead]["status"]
            row[k] = {"lead": lead, "status": status}
        rows.append(row)
    return {
        "n": len(rows),
        **{
            k: dict(Counter(row[k]["status"] for row in rows))
            for k in ("adaptive", "fixed")
        },
    }, rows
