"""Fixed end-of-July analyst replay. Scoring is the only reader of outcomes.json."""

import json
from pathlib import Path
from statistics import mean

from research.hypogen2.tw_earnings import replay as tw
from research_app.analyst_numbers import Packet, Statement, forecast, month_end
from research_app.tw_earnings import Request, check_link, sign

ROOT = Path(__file__).resolve().parent
CODES = ("2330", "2303", "2408", "2454")


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def packet(code):
    """No requested month or later earnings in the initial information set."""
    if code not in CODES:
        raise KeyError(code)
    events, years = tw.archive()
    brief = tw.prepare(years, code, tw.TARGET, events[code])
    sources = {str(y): r.source for (c, y), r in years.items() if c == code}
    return Packet(
        **read("inputs.json")[code], sales=Request(brief=brief), history_sources=sources
    )


def revision(original):
    """Revisit only earnings. No later price or later income statement is needed."""
    _, years = tw.archive()
    brief = original.sales.brief
    observations = []
    steps = []
    for month in brief.query_dates:
        observations.append(tw.reveal(years, original.code, brief, month))
        request = Request(brief=brief, observations=observations)
        packet = Packet(
            **{
                **original.model_dump(),
                "as_of": brief.cutoff,
                "market": None,
                "sales": request,
            }
        )
        result = forecast(packet)
        base = result["scenarios"]["base"]
        steps.append(
            {
                "evidence": observations[-1].model_dump(mode="json"),
                "first": base["quarters"][0],
                "four_eps": base["eps"],
                "revision_paths": result["revision_paths"],
                "gross_breakeven_pct": result["checks"].get("gross_breakeven_pct"),
                "priority": next(iter(result["checks"]["questions"]), None),
            }
        )
    return {"as_of": brief.cutoff.isoformat(), "steps": steps}


def review(report):
    """Only for the fixed historical examples, never called for an arbitrary POST."""
    p = report["packet"]
    code = p["code"]
    data = read("outcomes.json")[code]
    model = report["scenarios"]["base"]
    price = data["price"]
    check_link(price["source"])
    check_link(price["crosscheck"])
    if (
        any(data[k] != p[k] for k in ("code", "unit", "eps_basis"))
        or price["month"] != report["market"]["target_month"]
        or not 0 < price["close"] < 1e9
        or len(data["quarters"]) != 4
    ):
        raise ValueError("對帳資料的公司、口徑、月份或筆數不符。")
    quarters = [Statement.model_validate(q) for q in data["quarters"]]
    errors = []
    for q, row in zip(quarters, model["quarters"], strict=True):
        if (
            q.period != row["period"]
            or q.published.isoformat() <= p["as_of"]
            or q.published > month_end(price["month"])
        ):
            raise ValueError("對帳期間或公告日不符。")
        errors.append(
            {
                "period": q.period,
                "eps_delta": row["eps"] - q.eps if row["eps"] is not None else None,
                "revenue_ape": 100 * abs(row["revenue_m"] / q.revenue_m - 1),
                "gross_pp": row["gross_pct"] - 100 * q.gross_m / q.revenue_m,
                "operating_delta_m": row["operating_m"] - q.operating_m,
                "net_delta_m": row["net_m"] - q.net_m,
            }
        )
    eps = sum(q.eps for q in quarters)
    first = quarters[0]
    last = p["quarters"][-1]
    est = model["quarters"][0]

    def move(v):
        return sign(round(v, 2) - last["eps"])

    def pair(rev, gross):
        return (
            sign(rev - last["revenue_m"]),
            sign(round(gross, 1) - round(100 * last["gross_m"] / last["revenue_m"], 1)),
        )

    result = {
        "actual": data,
        "errors": errors,
        "actual_eps": eps,
        "quarter_eps_flat_ae": abs(first.eps - last["eps"]),
        "four_eps_flat_ae": abs(eps - report["market"]["ttm_eps"]),
        "pair_hit": pair(first.revenue_m, 100 * first.gross_m / first.revenue_m)
        == pair(est["revenue_m"], est["gross_pct"]),
        "eps_hit": move(est["eps"]) == move(first.eps)
        if est["eps"] is not None
        else None,
        "profit_sign_hit": sign(round(est["eps"], 2)) == sign(first.eps)
        if est["eps"] is not None
        else None,
        "quarter_eps_ae": abs(errors[0]["eps_delta"])
        if errors[0]["eps_delta"] is not None
        else None,
        "four_eps_ae": abs(eps - model["eps"]) if model["eps"] is not None else None,
        "price_ape": None,
        "flat_price_ape": None,
        "price_attribution": None,
    }
    if model["price"] is not None:
        quoted = price["close"]
        result["price_ape"] = 100 * abs(model["price"] / quoted - 1)
        result["flat_price_ape"] = 100 * abs(report["market"]["close"] / quoted - 1)
        result["price_attribution"] = {
            "earnings": (eps - model["eps"]) * model["pe"],
            "remaining": quoted - eps * model["pe"],
        }
    return result


def evaluate():
    # Construct all information sets and forecasts before joining a single outcome.
    records = [packet(code) for code in CODES]
    reports = [forecast(p) for p in records]
    revisions = [revision(p) for p in records]
    rows = {}
    for r, update in zip(reports, revisions, strict=True):
        base = r["scenarios"]["base"]
        scored = review(r)
        first = Statement.model_validate(scored["actual"]["quarters"][0])
        revised = update["steps"][-1]["first"]
        rows[r["packet"]["code"]] = {
            "estimate": {
                key: base[key] for key in ("eps", "pe", "price", "price_status")
            },
            "first": base["quarters"][0],
            "first_actual_eps": scored["actual"]["quarters"][0]["eps"],
            "actual_close": scored["actual"]["price"]["close"],
            "revised_first_eps": revised["eps"],
            "revised_eps_ae": abs(revised["eps"] - first.eps)
            if revised["eps"] is not None
            else None,
            "quarter_revenue_ape": scored["errors"][0]["revenue_ape"],
            "revised_revenue_ape": 100
            * abs(revised["revenue_m"] / first.revenue_m - 1),
            **{k: v for k, v in scored.items() if k not in ("actual", "errors")},
        }
    summary = {}
    for metric, control in (
        ("quarter_eps_ae", "quarter_eps_flat_ae"),
        ("four_eps_ae", "four_eps_flat_ae"),
        ("price_ape", "flat_price_ape"),
    ):
        matched = [
            r for r in rows.values() if r[metric] is not None and r[control] is not None
        ]
        summary[metric] = {
            "n": len(matched),
            "model": mean(r[metric] for r in matched) if matched else None,
            "flat": mean(r[control] for r in matched) if matched else None,
        }
    update_summary = {}
    for metric, before, after in [
        ("revenue_mape", "quarter_revenue_ape", "revised_revenue_ape"),
        ("eps_mae", "quarter_eps_ae", "revised_eps_ae"),
    ]:
        valid = [
            r for r in rows.values() if r[before] is not None and r[after] is not None
        ]
        update_summary[metric] = {
            "n": len(valid),
            "initial": mean(r[before] for r in valid) if valid else None,
            "two_months": mean(r[after] for r in valid) if valid else None,
            "improved": sum(r[after] < r[before] for r in valid),
        }
    return {
        "design": "historical_2025-07-31",
        "summary": summary,
        "updates": update_summary,
        "rows": rows,
    }


if __name__ == "__main__":
    print(tw.encode(evaluate()), end="")
