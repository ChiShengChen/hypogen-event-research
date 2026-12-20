"""Offline V9 scoring. Generate and write all calls before reading any outcome."""

import json
import random
import sys
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
from math import isclose
from pathlib import Path
from statistics import fmean, median

from research_app.desk.horizon import Pricing, project, value

PRICE = (
    "flat",
    "trailing_history",
    "v6_spot",
    "v4_history",
    "eps_only",
    "pe_only",
    "both",
)
EPS = ("trailing", "v4", "v6", "persist", "reverse")


def predict(x):
    result = {
        k: x[k]
        for k in ("id", "period", "group", "code", "name", "as_of", "snapshot", "close")
    }
    result["source"] = x.get(
        "source", "FinMind" if None not in x["past"] else "missing"
    )
    if None in x["past"] or not x["comparable"]:
        return dict(result, status="history" if None in x["past"] else "prior_action")
    paths = project(x["past"], x["eps_v4"], x["eps_v6"])
    market = None
    if x["close"] is not None:
        market = Pricing(
            code=x["code"],
            as_of=x["as_of"],
            close=x["close"],
            comparable=x["comparable"],
            history_pe=x["history_pe"],
            peers=x["peers"],
            locator="證交所每日收盤行情與月末正本益比",
            source="https://www.twse.com.tw/zh/trading/historical/mi-index.html",
        )
    val = value(paths, market)
    return dict(result, status=val["status"], projection=paths, market=val)


def direction(v, base):
    return (
        0 if isclose(v, base, rel_tol=1e-12, abs_tol=1e-10) else 1 if v > base else -1
    )


def touched(price, start, series):
    side = direction(price, start)
    if not side or None in series:
        return None
    return any((p - price) * side >= 0 for p in series)


def settle(p, y):
    if p["id"] != y["id"] or len(y["prices"]) != 12 or len(y["actual"]) != 4:
        raise ValueError("unpaired or incomplete observation vector")
    when = date.fromisoformat(p["as_of"])
    if y["due"][:7] != f"{when.year + 1}-{when.month:02}":
        raise ValueError("wrong maturity")
    close = y["prices"][-1]
    r = dict(
        p,
        due=y["due"],
        end=close,
        strict=y["strict"],
        matched=y["matched"],
        exact=y["exact"],
    )
    if "projection" not in p:
        return dict(r, eps_status=p["status"], price_status=p["status"])
    if y["action"]:
        return dict(r, eps_status="action", price_status="action")
    a = y["actual"]
    r["eps_status"] = "missing_actual" if None in a else "scored"
    if None not in a:
        total = sum(a)
        proj = p["projection"]
        r.update(
            actual=a,
            actual_eps=total,
            eps_errors={k: abs(v - total) for k, v in proj["totals"].items()},
            eps_inside=proj["band"][0] <= total <= proj["band"][1],
        )
        r["next"] = direction(
            abs(a[1] - proj["paths"]["persist"][1]), abs(a[1] - proj["paths"]["v6"][1])
        )
    r["price_status"] = p["status"]
    if not close:
        r["price_status"] = "missing_end"
        return r
    if not p["close"]:
        return r
    start = p["close"]
    r["cash"] = y["cash"]
    r["total_return"] = (close + y["cash"] - start) / start
    prices = p["market"].get("prices", {})
    if p["status"] == "available":
        r["price_status"] = (
            "scored" if all(prices[k] is not None for k in PRICE) else "v4_loss"
        )
    if prices.get("both") is not None:
        r["touch"] = touched(prices["both"], start, y["prices"])
    r["price_errors"] = {
        k: 100 * abs(v - close) / start for k, v in prices.items() if v is not None
    }
    r["price_direction"] = {
        k: direction(v, start) == direction(close, start)
        for k, v in prices.items()
        if v is not None
    }
    band = p["market"].get("band")
    if band:
        r.update(
            price_inside=band[0] <= close <= band[1],
            price_width=100 * (band[1] - band[0]) / start,
        )
    return r


def mean(v):
    v = list(v)
    return fmean(v) if v else None


def summarize(rows):
    e = [r for r in rows if r["eps_status"] == "scored"]
    p = [r for r in rows if r["price_status"] == "scored"]
    secondary = [
        r
        for r in rows
        if r.get("price_errors", {}).get("eps_only") is not None
        and "v4_history" in r["price_errors"]
    ]
    return {
        "n": len(rows),
        "firms": len({r["code"] for r in rows}),
        "eps_n": len(e),
        "eps_firms": len({r["code"] for r in e}),
        "price_n": len(p),
        "price_firms": len({r["code"] for r in p}),
        "eps_mae": {k: mean(r["eps_errors"][k] for r in e) for k in EPS},
        "quarterly_mae": {
            k: [
                mean(abs(r["projection"]["paths"][k][i] - r["actual"][i]) for r in e)
                for i in range(4)
            ]
            for k in EPS
        },
        "eps_coverage": mean(r["eps_inside"] for r in e),
        "eps_width": mean(
            r["projection"]["band"][1] - r["projection"]["band"][0] for r in e
        ),
        "next_quarter": Counter(
            {
                k: sum(r["next"] == i for r in e)
                for k, i in (("persist", -1), ("tie", 0), ("expire", 1))
            }
        ),
        "prices": {
            k: {
                "error_pct": mean(r["price_errors"][k] for r in p),
                "median_pct": median(r["price_errors"][k] for r in p) if p else None,
                "direction": sum(r["price_direction"][k] for r in p),
                "vs_flat": sum(
                    r["price_errors"][k] < r["price_errors"]["flat"] for r in p
                ),
            }
            for k in PRICE
        },
        "history_only_n": len(secondary),
        "history_only_pct": {
            k: mean(r["price_errors"][k] for r in secondary)
            for k in ("flat", "v4_history", "eps_only")
        },
        "price_band_n": sum("price_inside" in r for r in p),
        "price_coverage": mean(r["price_inside"] for r in p if "price_inside" in r),
        "price_width_pct": mean(r["price_width"] for r in p if "price_inside" in r),
        "touch_n": sum(r["touch"] is not None for r in p),
        "touches": sum(r["touch"] is True for r in p),
        "realized_cash_return_pct": mean(100 * r["total_return"] for r in p),
        "realized_price_change_pct": mean(100 * (r["end"] / r["close"] - 1) for r in p),
        "eps_status": Counter(r["eps_status"] for r in rows),
        "price_status": Counter(r["price_status"] for r in rows),
    }


def paired(rows, kind, arm, control, draws=10000):
    groups = defaultdict(list)
    for r in rows:
        if r[kind + "_status"] == "scored":
            v = r[kind + "_errors"]
            groups[r["code"]].append(v[arm] - v[control])
    if len(groups) < 2:
        return None
    cells = [(sum(g), len(g)) for _, g in sorted(groups.items())]
    n = sum(k for _, k in cells)
    total = sum(s for s, _ in cells)
    rng = random.Random(91220)
    boot = []
    for _ in range(draws):
        costs, counts = zip(*rng.choices(cells, k=len(cells)))
        boot.append(sum(costs) / sum(counts))
    boot.sort()
    leave = [(total - s) / (n - k) for s, k in cells]
    return {
        "n": n,
        "delta": total / n,
        "issuer_delta": mean(s / k for s, k in cells),
        "issuer_wins": sum(s < 0 for s, _ in cells),
        "issuers": len(cells),
        "leave_one_out": [min(leave), max(leave)],
        "ci95": [boot[int(0.025 * draws)], boot[int(0.975 * draws) - 1]],
    }


def score(rows):
    out = {
        "all": summarize(rows),
        "strict": summarize([r for r in rows if r["strict"]]),
        "issuer_snapshot_matches_D": len(
            {r["code"] for r in rows if r["exact"] is True}
        ),
        "archive_matches": sum(r["matched"] for r in rows),
        "pairing": {
            arm + "_minus_" + base: paired(rows, kind, arm, base)
            for kind, arm, base in (
                ("eps", "v6", "v4"),
                ("eps", "v6", "trailing"),
                ("price", "both", "flat"),
                ("price", "both", "v4_history"),
                ("price", "eps_only", "v4_history"),
            )
        },
    }
    for by in ("group", "period", "source"):
        out[by] = {
            k: summarize([r for r in rows if r[by] == k])
            for k in sorted({r[by] for r in rows})
        }
    return out


def save(path, obj):
    path.write_text(
        json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2)
        + "\n",
        encoding="utf8",
    )
    return sha256(path.read_bytes()).hexdigest()


def run(src, out):
    out.mkdir(parents=True, exist_ok=True)
    x = json.loads((src / "inputs.json").read_bytes())
    if not x or len({v["id"] for v in x}) != len(x):
        raise ValueError("duplicate/empty inputs")
    calls = [predict(v) for v in x]
    signature = save(out / "calls.json", calls)
    y = json.loads((src / "outcomes.json").read_bytes())
    table = [settle(p, obs) for p, obs in zip(calls, y, strict=True)]
    report = score(table)
    report["calls_sha256"] = signature
    report["files"] = {
        name: sha256((src / (name + ".json")).read_bytes()).hexdigest()
        for name in ("inputs", "outcomes")
    }
    save(out / "scores.json", table)
    save(out / "summary.json", report)
    print(report["all"]["eps_n"], report["all"]["price_n"], signature)


if __name__ == "__main__":
    run(*(Path(p) for p in sys.argv[1:]))
