"""Outcome join, deliberately separate from the forecaster and replay."""

from datetime import date
from statistics import mean

from research_app.analyst_coverage import Release
from research_app.tw_earnings import sign

from .replay import TARGET, amount, archive, encode, read


def quarterly(row, years):
    i = int(row["target"][:4]) * 12 + (int(row["target"][-1]) - 1) * 3
    return round(sum(amount(years, row["code"], j) for j in range(i, i + 3)), 3)


def mark(row, truth):
    sales = row["forecast_m"]
    actual_direction = sign(truth - row["base_m"])
    return {
        "code": row["code"],
        "target": row["target"],
        "actual_m": truth,
        "direction": actual_direction,
        "errors": {k: 100 * abs(v / truth - 1) for k, v in sales.items()},
        "hits": {
            k: int(sign(v - row["base_m"]) == actual_direction)
            for k, v in sales.items()
        },
        "extra": row["extra"],
        "outside": row["outside"],
        "reranked": row["reranked"],
        "first_month": row["month"] == next(iter(sorted(row["gains_m"]))),
    }


def stats(rows):
    n = len(rows)
    extra = sum(r["extra"] for r in rows)
    summary = {}
    for k in rows[0]["errors"]:
        reads = {"flat": 0, "zero": 0, "both": 2 * n, "auto": n + extra}.get(k, n)
        summary[k] = {
            "reads": reads,
            "mape": mean(r["errors"][k] for r in rows),
            "hits": sum(r["hits"][k] for r in rows),
        }

    def mixture(a, b, p):
        return {
            key: (1 - p) * summary[a][key] + p * summary[b][key]
            for key in ("reads", "mape", "hits")
        }

    summary["random"] = mixture("first", "second", 0.5)
    summary["random_extra"] = mixture("active", "both", extra / n)

    def compare(a, b):
        diff = [x["errors"][a] - x["errors"][b] for x in rows]
        return {
            "better": sum(d < 0 for d in diff),
            "tie": diff.count(0),
            "worse": sum(d > 0 for d in diff),
        }

    return {
        "n": n,
        "first_month": sum(r["first_month"] for r in rows),
        "expanded": sum(r["outside"] for r in rows),
        "reranked": sum(r["reranked"] for r in rows),
        "extra": extra,
        "policies": {
            k: {name: round(v, 4) for name, v in vals.items()}
            for k, vals in summary.items()
        },
        "active_vs_first": compare("active", "first"),
        "active_vs_second": compare("active", "second"),
        "expand_vs_closed": compare("active", "no_expand"),
        "auto_vs_active": compare("auto", "active"),
    }


def evaluate():
    events, years = archive()
    predictions = read("predictions.json")
    releases = read("outcomes.json")
    answers = {o["code"]: Release.model_validate(o["release"]) for o in releases}
    if len(releases) != len(events) or set(answers) != set(events):
        raise ValueError("季報不齊或重複。")
    panel = [mark(r, quarterly(r, years)) for r in predictions["panel"]]
    if len(panel) != 48 or {(r["code"], r["target"]) for r in panel} != {
        (code, f"{y}Q{q}")
        for code in events
        for y in range(2023, 2026)
        for q in range(1, 5)
    }:
        raise ValueError("回放期間不完整。")
    cases = []
    stripped = []
    audits = []
    for r in predictions["cases"]:
        code = r["code"]
        a = answers[code]
        if (
            a.issuer != events[code].issuer
            or a.currency != "TWD"
            or a.scale != "millions"
            or a.basis != "IFRS"
            or a.period_end != date(2025, 9, 30)
            or r["target"] != TARGET
            or a.published_at.date() <= date.fromisoformat(r["reports"][0]["cutoff"])
        ):
            raise ValueError("季報的公司、期間、時點或口徑不符。")
        truth = float(a.actual.revenue)
        rollup = quarterly(r, years)
        if abs(truth - rollup) > 5:
            raise ValueError("季報與月營收合計差異超出揭露精度。")
        cases.append(mark(r, truth))
        control = next(
            p
            for p in predictions["panel"]
            if p["code"] == code and p["target"] == TARGET
        )
        stripped.append(mark(control, truth))
        audits.append(
            {
                "code": code,
                "reported_m": truth,
                "monthly_sum_m": rollup,
                "qoq_pct": round(100 * (truth / r["base_m"] - 1), 3),
                "delta_m": round(truth - rollup, 3),
                "errors_pct": {k: round(v, 4) for k, v in cases[-1]["errors"].items()},
                "direction_hits": cases[-1]["hits"],
            }
        )
    if len(cases) != len(events) or {r["code"] for r in cases} != set(events):
        raise ValueError("缺少個案或個案重複。")
    return {
        "cases": stats(cases),
        "without_outlook": stats(stripped),
        "audit": audits,
        "panel": stats(panel),
        "by_year": {
            str(y): stats([r for r in panel if r["target"][:4] == str(y)])
            for y in range(2023, 2026)
        },
        "by_code": {c: stats([r for r in panel if r["code"] == c]) for c in events},
        "ex_primary": stats([r for r in panel if r["target"] != TARGET]),
        "panel_actuals": [
            {k: r[k] for k in ("code", "target", "actual_m")} for r in panel
        ],
    }


if __name__ == "__main__":
    print(encode(evaluate()), end="")
