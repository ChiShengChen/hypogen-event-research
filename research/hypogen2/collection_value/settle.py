"""Score the committed forecasts once the quarters are reported.

Fill outcomes.json: {"G01": {"revenue": "USD 16,100 thousand", "url": "...", "reported_on": "YYYY-MM-DD"}, ...}
For G10, whose year-earlier revenue was not known, add "year_ago_revenue" from the release.

Growth is measured against the year-earlier revenue that every arm was shown, even if the issuer
later restates it (G04 and G07 have divestments), because that is the number the arms forecast on.
Score: mean pinball loss over the 10th, 50th and 90th percentiles, in percentage points; lower is better.
"""
from pathlib import Path
import json, sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run import ARMS, growth, money, read  # noqa: E402

LEVELS = {"p10": 0.1, "p50": 0.5, "p90": 0.9}


def pinball(forecast, actual):
    return sum(max(q * (actual - forecast[k]), (q - 1) * (actual - forecast[k])) for k, q in LEVELS.items()) / 3


def settle(events, forecasts, outcomes):
    rows = []
    for e in events:
        o = outcomes.get(e["id"])
        if not o:
            continue
        base = e["next_quarter"].get("year_ago_revenue") or o["year_ago_revenue"]
        actual = (money(o["revenue"]) / money(base) - 1) * 100
        last = growth(e["last_quarter"])
        f = {**forecasts[e["id"]], "baseline": dict.fromkeys(LEVELS, last)}
        rows.append({"id": e["id"], "actual_pct": round(actual, 2), "loss": {a: round(pinball(f[a], actual), 3) for a in (*ARMS, "baseline")},
                     "inside_80": {a: f[a]["p10"] <= actual <= f[a]["p90"] for a in ARMS}})
    n = len(rows)
    return {"settled": n, "of": len(events), "rows": rows,
            "mean_loss": {a: round(sum(r["loss"][a] for r in rows) / n, 3) for a in (*ARMS, "baseline")} if n else {},
            "coverage_80": {a: sum(r["inside_80"][a] for r in rows) for a in ARMS}}


if __name__ == "__main__":
    result = settle(read(HERE / "events.json"), read(HERE / "summary.json")["forecasts"], read(HERE / "outcomes.json"))
    (HERE / "settlement.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=1))
