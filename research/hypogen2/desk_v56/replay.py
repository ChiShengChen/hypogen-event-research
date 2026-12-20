"""Walk forward without exposing a target-quarter statement to the predictor."""

import json
import math
import sys
from collections import Counter
from pathlib import Path
from statistics import mean

from pydantic import ValidationError

from research.hypogen2.analyst_v3 import replay as old
from research.hypogen2.analyst_v4 import replay as v4
from research_app import analyst_numbers as fin
from research_app import analyst_v3 as v3
from research_app import tw_earnings as tw
from research_app.desk.shadow import compare

from .snapshots import load, panels

PERIODS = {"C": (13, 14, 15, 17, 18), "D": (9, 10, 11, 13, 14, 15, 17, 18)}


class Blocked(ValueError):
    pass


def statement(d, j, shares=False):
    t = old.period_at(j)
    if t not in d["quarters"]:
        raise Blocked(d["reasons"].get(t, "missing_quarter"))
    r, g, o, n, e = d["quarters"][t]
    try:
        return fin.Statement(
            period=t,
            published=old.assumed_date(j),
            revenue_m=r,
            gross_m=g,
            operating_m=o,
            net_m=n,
            eps=e,
            shares_m=d["shares"].get(t) if shares else None,
            source=d["quarterly"],
        )
    except ValidationError as exc:
        raise Blocked("prior_basis") from exc


def packet(code, d, i, budget):
    rows = [statement(d, j, j == i - 1) for j in range(i - 4, i)]
    try:
        m = [d["m"][tw.ym(2022 * 12 + j)] for j in range(i * 3 + budget)]
    except KeyError as exc:
        raise Blocked("missing_month") from exc
    if any(x <= 0 for x in m):
        raise Blocked("invalid_month")
    for j, row in enumerate(rows, i - 4):
        total = sum(m[3 * j : 3 * j + 3])
        if abs(total - round(1000 * row.revenue_m, 5)) > max(5000, total * 0.001):
            raise Blocked("reconciliation")
    req = old.ext_brief(
        code,
        {"name": d["name"], "monthly_source": d["monthly"], "months": m},
        i,
        budget,
    )
    try:
        p = fin.Packet(
            as_of=req.brief.cutoff,
            code=code,
            eps_basis="reported",
            sales=req,
            unit="TWD_m",
            locator="外部歷史回放，取得日與原始發布日未逐筆核實",
            history_sources={k[:4]: d["monthly"] for k in req.brief.history},
            quarters=rows,
        )
    except ValidationError as exc:
        if "季度與歷史月營收不一致" in str(exc):
            raise Blocked("reconciliation") from exc
        raise
    return v3.Input(packet=p, sector=d["sector"])


def make_row(data, r):
    p = data.packet
    f = r["v3"]
    c = compare(data, r)
    h = p.quarters
    gm = [100 * q.gross_m / q.revenue_m for q in h]
    prev = h[-1]
    sales = p.sales.brief.past
    growth = [
        math.log(o.sales_m / sales[-12 + j]) for j, o in enumerate(p.sales.observations)
    ]
    features = {
        "margins": [v - f["gross_pct"] for v in gm] + [f["gross_pct"]],
        "sales": [math.log(f["revenue_m"] / prev.revenue_m), *growth],
        "cost": [(q.revenue_m - q.gross_m) / prev.revenue_m for q in h[:-1]],
    }
    return {
        "code": p.code,
        "sector": data.sector,
        "period": f["period"],
        "budget": r["budget"],
        "cutoff": r["as_of"],
        "last": prev.eps,
        "year": h[-4].eps,
        "v4": f["eps"],
        "v6": c["eps"],
        "changed": c["applied"],
        "reason": c["reason"],
        "method": r["share_method"],
        "gm": f["gross_pct"],
        "gm6": c["gross_pct"],
        "x": features,
        "scale": f["revenue_m"] / r["shares_m"] if r["shares_m"] else None,
        "screen": r["screen"]["call"],
    }


def band(pool, row, arm):
    # Same grade and order statistic as V3, using each arm's own past misses.
    items = [
        s
        for s in pool
        if s["period"] < row["period"]
        and s["budget"] == row["budget"]
        and s.get(arm) is not None
    ]
    peers = [s for s in items if s["sector"] == row["sector"]]
    data = peers if len(peers) >= 20 else items
    rank = math.ceil(0.9 * (len(data) + 1))
    if rank > len(data):
        return None
    error = sorted(abs(x[arm] - x["actual"]) / x["scale"] for x in data)[rank - 1]
    w = error * row["scale"]
    return [row[arm] - w, row[arm] + w]


def evaluate(group, panel, budget, periods=None):
    feedback = []
    scored = []
    audit = {}
    forecasts = []
    for i in periods or PERIODS[group]:
        t = old.period_at(i)
        frozen = {}
        for code, d in sorted(panel.items()):
            identity = code + "-" + t
            try:
                data = packet(code, d, i, budget)
            except Blocked as ex:
                audit[identity] = str(ex)
                continue
            r = v3.forecast(data, feedback)
            if not r["shares_m"]:
                audit[identity] = "missing_shares"
                frozen[code] = (r, None)
                continue
            row = make_row(data, r)
            row["cohort"] = group
            for a in ("v4", "v6"):
                row["band_" + a] = band(scored, row, a)
            forecasts.append(row.copy())
            frozen[code] = (r, row)
        # Only here is the target quarter accessed, after every issuer's predictions.
        for code, (r, row) in frozen.items():
            d = panel[code]
            identity = code + "-" + t
            try:
                actual = statement(d, i)
            except Blocked:
                actual = None
            if actual is not None:
                feedback.append(v3.settle(r, actual, actual.published))
            if row is None:
                continue
            label = d.get("labels", {}).get(t)
            if label is None and actual is not None:
                label = actual.eps
            if label is None:
                audit[identity] = "missing_label"
                continue
            audit[identity] = "scored"
            row.update(
                actual=label,
                actual_gm=100 * actual.gross_m / actual.revenue_m if actual else None,
                eps_conflict=d["discrepancies"].get(t) == "broker_eps",
                history_conflict=any(
                    d["discrepancies"].get(old.period_at(j)) == "broker_eps"
                    for j in range(i - 4, i)
                ),
            )
            scored.append(row)
    return scored, audit, forecasts


def historical(path):
    from research.hypogen2.analyst_v2 import panel

    a, b, s = [
        load(path / f) for f in ("panel.json", "single_quarters.json", "owners.json")
    ]
    d = v4.reconcile(v4.checked_panel(a, b)[0], s)
    result = {}
    for budget in (0, 1, 2):
        rows = []
        feedback = []
        for i in v4.PERIODS:
            frozen = {
                c: v4.predict(c, v, i, budget, feedback, "weighted", s)
                for c, v in sorted(d.items())
            }
            for c, (_, _, r, _) in frozen.items():
                if not r:
                    continue
                if r["shares_m"]:
                    x = d[c]
                    q = [old.ext_statement(x, j) for j in range(i - 4, i)]
                    req = old.ext_brief(c, x, i, budget)
                    p = fin.Packet(
                        code=c,
                        as_of=req.brief.cutoff,
                        sales=req,
                        unit="TWD_m",
                        eps_basis="reported",
                        quarters=q,
                        history_sources={
                            k[:4]: x["monthly_source"] for k in req.brief.history
                        },
                        locator="歷史核對",
                    )
                    row = make_row(v3.Input(packet=p, sector=x["sector"]), r)
                    rows.append(row | {"actual": x["quarters"][i][5]})
                try:
                    act = old.ext_statement(d[c], i)
                except ValidationError:
                    continue
                feedback.append(v3.settle(r, act, act.published))
        result["A" + str(budget)] = rows
        host = panel.Panel()
        feedback = []
        rows = []
        for code, t in sorted(panel.targets(), key=lambda x: (x[1], x[0])):
            if panel.cohort(code, t) == "development":
                continue
            p = host.packet(code, t, budget).model_copy(update={"market": None})
            data = v3.Input(packet=p, sector=old.SECTORS[code])
            r = v3.forecast(data, feedback)
            actual = host.actual(code, t, p.as_of.isoformat())
            rows.append(make_row(data, r) | {"actual": actual.eps})
            feedback.append(v3.settle(r, actual, actual.published))
        result["B" + str(budget)] = rows
    return {
        k: dict(
            n=len(v),
            **{
                key: round(mean(abs(r[key] - r["actual"]) for r in v), 6)
                for key in ("last", "year", "v4", "v6")
            },
        )
        for k, v in result.items()
    }


def export(path, out):
    out.mkdir(exist_ok=True)
    restored = v4.main(
        [path / f for f in ("panel.json", "single_quarters.json", "owners.json")]
    )
    if restored != v4.read("results.json"):
        raise ValueError("V4 changed")
    (out / "prior.json").write_text(old.encode(historical(path)))
    data = panels(path)
    manifest = {
        g: {
            c: {
                k: v
                for k, v in d.items()
                if k
                in (
                    "sector",
                    "name",
                    "quarterly",
                    "monthly",
                    "verification",
                    "hashes",
                    "broker_rows",
                )
            }
            for c, d in panel.items()
        }
        for g, panel in data.items()
    }
    if sum(d["hashes"]["json"] is not None for d in manifest["D"].values()) < 250:
        raise ValueError("incomplete capture")
    (out / "manifest.json").write_text(old.encode(manifest))
    for group, companies in data.items():
        for budget in (0, 1, 2):
            rows, audit, forecasts = evaluate(group, companies, budget)
            print(group, budget, len(rows), Counter(audit.values()), flush=True)
            for label, v in [("rows", rows), ("audit", audit), ("frozen", forecasts)]:
                (out / f"{group}{budget}-{label}.json").write_text(
                    json.dumps(v, sort_keys=True, allow_nan=False)
                )


if __name__ == "__main__":
    export(Path(sys.argv[1]), Path(sys.argv[2]))
