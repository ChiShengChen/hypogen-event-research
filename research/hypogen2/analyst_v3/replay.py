"""Chronological diagnostics. Supplemental data must be supplied separately."""

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import mean

from pydantic import ValidationError

from research.hypogen2.analyst_v2 import panel
from research_app import analyst_numbers as v1
from research_app import analyst_v2 as v2
from research_app import analyst_v3 as v3
from research_app import tw_earnings as tw

ROOT = Path(__file__).resolve().parent
SECTORS = {
    "2409": "光電業",
    "2337": "半導體業",
    "2330": "半導體業",
    "2303": "半導體業",
    "2454": "半導體業",
    "2408": "半導體業",
}
TURNS = {"to_profit", "to_loss"}


def encode(data):
    return json.dumps(
        data, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False
    )


def accuracy(rows, key):
    valid = [r for r in rows if r[key] is not None]
    tp = sum(r[key] in TURNS and r[key] == r["actual"] for r in valid)
    actual = sum(r["actual"] in TURNS for r in rows)
    return {
        "scored": len(valid),
        "abstain": len(rows) - len(valid),
        "actual": actual,
        "tp": tp,
        "fp": sum(r[key] in TURNS for r in valid) - tp,
        "unrecovered": actual - tp,
        "to_profit": sum(r[key] == r["actual"] == "to_profit" for r in valid),
        "to_loss": sum(r[key] == r["actual"] == "to_loss" for r in valid),
    }


def metrics(rows):
    admitted = [r for r in rows if r["reason"] is None]
    paired = [r for r in admitted if r["v3"] is not None and r["v2"] is not None]
    calibrated = [r for r in paired if r["covered"] is not None]

    def mae(group, key):
        return round(mean(abs(r[key]) for r in group), 6) if group else None

    return {
        "n": len(rows),
        "issuers": len({r["code"] for r in rows}),
        "input_gaps": dict(Counter(r["reason"] for r in rows if r["reason"])),
        "full_n": len(admitted),
        "matched_eps_n": len(paired),
        "matched_issuers": len({r["code"] for r in paired}),
        "uncertain": sum(r["review"] for r in admitted),
        "observed_turns_on_review": sum(
            r["review"] and r["actual"] in TURNS for r in admitted
        ),
        "all_screen": accuracy(rows, "screen"),
        "always_hold": accuracy(rows, "always_hold"),
        "prior_momentum": accuracy(rows, "momentum"),
        "paired_screen": accuracy(paired, "screen"),
        "v2_turn": accuracy(paired, "v2"),
        "v3_point_turn": accuracy(paired, "v3"),
        "gm_mae_pp": {key: mae(admitted, "gm_" + key) for key in ("flat", "v2", "v3")},
        "eps_mae": {key: mae(paired, "eps_" + key) for key in ("flat", "v2", "v3")},
        "interval": {
            "n": len(calibrated),
            "covered": sum(r["covered"] for r in calibrated),
            "mean_width": mae(calibrated, "width"),
        },
    }


def summarize(scored):
    return {
        "all": metrics(scored),
        "by_issuer": {
            c: metrics([r for r in scored if r["code"] == c])
            for c in sorted({r["code"] for r in scored})
        },
    }


def grade(code, history, signal, actual_eps, actual_gm, report=None, reason=None):
    last = history[-1]
    row = {
        "code": code,
        "actual": v2.transition(last.eps, actual_eps),
        "reason": reason,
        "momentum": v2.transition(last.eps, 2 * last.eps - history[-2].eps),
        "always_hold": "no_cross",
        "screen": signal["call"],
    }
    if report:
        for key in ("v2", "v3"):
            est = report[key]
            row["gm_" + key] = est["gross_pct"] - actual_gm
            row[key] = v2.transition(last.eps, est["eps"])
            row["eps_" + key] = (
                est["eps"] - actual_eps if est["eps"] is not None else None
            )
        row["gm_flat"] = 100 * last.gross_m / last.revenue_m - actual_gm
        row["eps_flat"] = last.eps - actual_eps
        row["review"] = report["decision"] != "review"
        band = report["interval"]
        row["covered"] = None
        if band["status"] == "empirical":
            row["covered"] = band["lower"] <= actual_eps <= band["upper"]
            row["width"] = band["upper"] - band["lower"]
    return row


def original():
    host = panel.Panel()
    result = {}
    for budget in (0, 1, 2):
        feedback = []
        scores = {"original_57": [], "development_4": []}
        for code, period in sorted(panel.targets(), key=lambda t: (t[1], t[0])):
            p = host.packet(code, period, budget).model_copy(update={"market": None})
            report = v3.forecast(v3.Input(packet=p, sector=SECTORS[code]), feedback)
            actual = host.actual(code, period, p.as_of.isoformat())
            group = (
                "development_4"
                if panel.cohort(code, period) == "development"
                else "original_57"
            )
            scores[group].append(
                grade(
                    code,
                    p.quarters,
                    report["screen"],
                    actual.eps,
                    100 * actual.gross_m / actual.revenue_m,
                    report,
                )
            )
            if group != "development_4":
                feedback.append(v3.settle(report, actual, actual.published))
        result[str(budget)] = {k: summarize(v) for k, v in scores.items()}
    return result


def period_at(i):
    return v1.quarter(2022 * 12, i)


def assumed_date(i):
    # Period-end + two calendar months. No claim that the source was released on this day.
    return v1.month_end(tw.ym(2022 * 12 + 3 * (i + 1) + 1))


def ext_brief(code, company, i, budget):
    start = 2022 * 12
    last = start + 3 * i
    month = company["monthly_source"]
    values = [a / 1000 for a in company["months"][: 3 * i + budget]]
    history = {tw.ym(start + t): x for t, x in enumerate(values[: 3 * i])}
    event = tw.Event(
        code=code,
        issuer=company["name"],
        published=v1.month_end(tw.ym(last)),
        source=month,
        locator="月表回放快照，非實際發布日",
        news="前季三個月營收合計",
        reported_previous_m=sum(values[3 * i - 3 : 3 * i]),
    )
    brief = tw.Brief(target=period_at(i), history=history, event=event)
    seen = [
        tw.Observation(
            month=tw.ym(last + j),
            sales_m=values[3 * i + j],
            source=month,
            available=brief.cutoff,
        )
        for j in range(budget)
    ]
    return tw.Request(brief=brief, observations=seen)


def ext_statement(company, j):
    revenue, gross, op, _, net, eps = company["quarters"][j]
    return v1.Statement(
        period=period_at(j),
        published=assumed_date(j),
        source=company["earnings_source"],
        revenue_m=revenue / 1000,
        gross_m=gross / 1000,
        operating_m=op / 1000,
        net_m=net / 1000,
        eps=eps,
    )


def ext_predict(code, company, i, budget, feedback):
    req = ext_brief(code, company, i, budget)
    hist = [
        v3.OperatingRow(r / 1000, g / 1000, o / 1000, e)
        for r, g, o, _, _, e in company["quarters"][i - 4 : i]
    ]
    sales = tw.forecast(req)["lead"]["total_m"]
    reg = v3.regime(req.brief.past, [o.sales_m for o in req.observations])
    signal = v3.screen(hist, sales, reg)
    try:
        statements = [ext_statement(company, j) for j in range(i - 4, i)]
    except ValidationError:
        return hist, signal, None, "prior_statement_basis"
    try:
        p = v1.Packet(
            as_of=req.brief.cutoff,
            code=code,
            eps_basis="reported",
            sales=req,
            unit="TWD_m",
            locator="彙整季報、稅後淨利及單季 EPS，揭露日為假設值",
            history_sources={
                k[:4]: company["monthly_source"] for k in req.brief.history
            },
            quarters=statements,
        )
    except ValidationError as e:
        if "季度與歷史月營收不一致" not in str(e):
            raise
        return hist, signal, None, "monthly_reconciliation"
    report = v3.forecast(v3.Input(packet=p, sector=company["sector"]), feedback)
    if signal != report["screen"]:
        raise AssertionError("operating screen changed with denominator availability")
    return hist, signal, report, None


def external(data):
    meta = json.loads((ROOT / "sources.json").read_text())
    if set(data) != set(meta):
        raise ValueError("require exact issuer panel")
    for code, d in data.items():
        if (
            any(d[k] != v for k, v in meta[code].items())
            or len(d["months"]) != 48
            or len(d["quarters"]) != 16
        ):
            raise ValueError("panel source or dimensions mismatch")
        if any(len(q) != 6 or q[0] <= 0 or q[1] > q[0] for q in d["quarters"]):
            raise ValueError("incompatible consolidated figures")
    result = {}
    for budget in (0, 1, 2):
        rows = []
        feedback = []
        for i in (9, 10, 11, 13, 14, 15):
            # Finish the entire cross section before admitting any outcome.
            frozen = {
                code: ext_predict(code, d, i, budget, feedback)
                for code, d in sorted(data.items())
            }
            for code, (history, signal, report, reason) in frozen.items():
                company = data[code]
                r, g, _, _, _, eps = company["quarters"][i]
                rows.append(
                    grade(code, history, signal, eps, 100 * g / r, report, reason)
                )
                if report:
                    try:
                        actual = ext_statement(company, i)
                    except ValidationError:
                        # The two reported labels can be scored independently,
                        # but no accounting-inconsistent row enters calibration.
                        continue
                    feedback.append(v3.settle(report, actual, actual.published))
        result[str(budget)] = summarize(rows)
    return result


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 1:
        print(encode(original()))
    else:
        raw = Path(sys.argv[1]).read_bytes()
        print(
            encode(
                {"sha256": sha256(raw).hexdigest(), "scores": external(json.loads(raw))}
            )
        )
