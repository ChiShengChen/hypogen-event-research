"""Stance dossiers: one hypothesis card joined to its playbook, the issuer's filed numbers and a valuation reading.

A dossier is what a researcher needs to take one hypothesis forward. It holds four things:

1. the card, unchanged;
2. the playbook (research/stance_playbook.py), with each zone turned into the reported number it stands for,
   how often the issuer's own history landed in that zone, when the filing is expected, and the settlement
   once the filing exists;
3. the issuer's financial statements as public at the cutoff: latest quarter, trailing twelve months, balance
   sheet, margins, free cash flow and cash runway, each with the filing it came from;
4. a valuation reading: what moving from the baseline to each threshold is worth through the channel the
   metric works through (earnings, cash, debt or share count). For an operating metric in a quarter, the same
   change is also written as `OperatingBaseline` and `HypothesisDriverLink` records, and its effect is
   computed by research_app/earnings.py itself.

Two commands call a model, and each gives a card a playbook. `decompose` runs the fixed decomposer, which
only translates and abstains when the card's claim is not one of its 25 concepts. `write` runs
research/stance_writer.py, which sees what the issuer files and may use a proxy; its records and dossiers go
to a folder ending in `-written`. A price is optional and comes from a file the researcher supplies. Without
one, the reading stops at earnings per share and percentages.

    python -m research.stance_dossier decompose --study dev72 --run dev72-revise-v4 --arm Nr4 --max-calls 60
    python -m research.stance_dossier build --study dev72 --run dev72-revise-v4 --arm Nr4 --now 2026-12-13
    python -m research.stance_dossier write --study dev72 --run dev72-revise-v4 --arm Nr4 --max-calls 110
    python -m research.stance_dossier build --study dev72 --run dev72-revise-v4 --arm Nr4 --written
    python -m research.stance_dossier build --study dev72 --cards sample.json --playbooks DIR --prices prices.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from research import economic_eval as ev
from research import stance_decompose as sd
from research import stance_playbook as sp
from research import stance_writer as sw
from research_app import earnings
from research_app.schema import DriverImpact, EarningsPlan, HypothesisDriverLink, OperatingBaseline

OUTPUT = Path("output/stance-dossier")
TAX = 0.21      # US statutory rate, applied to a pre-tax change when trailing net income is positive; else 0
PER_YEAR = {"quarter": 4, "half": 2, "nine_months": 4 / 3, "year": 1}
FLOAT_RANGE = (0.2, 5.0)    # market value over the last reported public float; outside it the price is suspect
MIN_FLOAT = 1e6             # a reported public float below this is a tagging error (dollars entered in millions)
STALE = 150                 # days from the latest balance sheet to the cutoff; a quarter plus its filing lag is about 135
QUARTER = ("revenue", "gross_profit", "operating_income", "net_income", "eps_diluted", "diluted_shares",
           "operating_cash_flow", "capex", "interest_expense", "rd_expense", "sga_expense")
TRAILING = ("revenue", "gross_profit", "operating_income", "net_income", "eps_diluted", "operating_cash_flow",
            "capex", "interest_expense")
BALANCE = ("cash", "short_term_debt", "long_term_debt", "shares_outstanding", "total_assets")
STANCES = ("bull", "base", "bear")

# metric -> (valuation channel, what one more unit of the metric does to the channel's quantity).
# total_assets and investments_fair_value measure size and have no channel.
CHANNELS = {
    "revenue": ("revenue", 1), "gross_profit": ("pretax", 1), "operating_income": ("pretax", 1),
    "net_interest_income": ("pretax", 1), "investment_income": ("pretax", 1), "interest_expense": ("pretax", -1),
    "rd_expense": ("pretax", -1), "sga_expense": ("pretax", -1), "net_income": ("net", 1), "eps_diluted": ("eps", 1),
    "operating_cash_flow": ("cash", 1), "capex": ("cash", -1), "share_repurchase": ("cash", -1),
    "cash": ("cash", 1), "cash_and_restricted": ("cash", 1),
    "short_term_debt": ("debt", 1), "long_term_debt": ("debt", 1), "notes_payable_current": ("debt", 1),
    "fhlb_advances": ("debt", 1), "operating_lease_current": ("debt", 1), "operating_lease_noncurrent": ("debt", 1),
    "shares_outstanding": ("shares", 1), "diluted_shares": ("shares", 1),
    # the writer's wider list (stance_writer.EXTRA); equity, liabilities and working-capital balances have no channel
    "stock_issuance_proceeds": ("cash", 1), "debt_proceeds": ("cash", 1), "debt_repayments": ("cash", -1),
    "financing_cash_flow": ("cash", 1), "investing_cash_flow": ("cash", 1), "acquisitions_paid": ("cash", -1),
    "dividends_paid": ("cash", -1), "trust_assets": ("cash", 1), "cost_of_revenue": ("pretax", -1),
    "operating_expenses": ("pretax", -1), "restructuring_charges": ("pretax", -1), "impairment_charges": ("pretax", -1),
    "stock_compensation": ("pretax", -1), "depreciation": ("pretax", -1), "pretax_income": ("pretax", 1),
    "income_tax": ("net", -1), "fhlb_bonds": ("debt", 1), "fhlb_discount_notes": ("debt", 1),
}
# metric -> (DriverImpact metric in research_app.earnings, sign). The app models revenue, gross margin and
# operating expenses, so a change in operating income enters as the opposite change in operating expenses.
LEVERS = {"revenue": ("segment_revenue", 1), "gross_profit": ("gross_margin", 1), "rd_expense": ("opex", 1),
          "sga_expense": ("opex", 1), "operating_income": ("opex", -1), "cost_of_revenue": ("gross_margin", -1),
          "restructuring_charges": ("opex", 1), "impairment_charges": ("opex", 1)}
SEGMENT = "consolidated"
# channel -> the effect whose sign says whether crossing a threshold helps a shareholder; debt has no such sign
MAIN = {"revenue": "revenue", "pretax": "net_income", "net": "net_income", "eps": "eps", "cash": "cash",
        "shares": "eps_at_same_income"}


def single(expression: str, table: dict) -> tuple[str, int] | None:
    """The one (name, sign) that every term of a metric expression agrees on, or None."""
    terms = sp.terms(expression)
    found = {(table[name][0], sign * table[name][1]) for sign, name in terms if name in table}
    return found.pop() if len(found) == 1 and all(name in table for _, name in terms) else None


def value(group: dict, name: str):
    return (group.get(name) or {}).get("value")


def ratio(top, bottom):
    return top / bottom if top is not None and bottom else None


# ------------------------------------------------------------------ financial statements at the cutoff


def cell(companyfacts: dict, metric: str, end: date, duration: str, as_of: date) -> dict | None:
    """One metric for one period as public at the cutoff, with the filing it came from."""
    found = sp.value(companyfacts, metric, end, duration, sp.known(as_of))[1]
    if not found:
        return None
    return {"value": found["value"], "period_end": found["period_end"], "filed": found["filed"],
            "accn": found["parts"][0]["accn"], "how": found["parts"][0]["how"]}


def quarter_ends(end: date) -> list[date]:
    return [end - timedelta(days=sp.STEP["quarter"] * step) for step in range(4)]


def fiscal_year(companyfacts: dict, metric: str, end: date, as_of: date) -> dict | None:
    """The latest fiscal year that ended within the past year."""
    return next((found for day in quarter_ends(end) if (found := cell(companyfacts, metric, day, "year", as_of))), None)


def trailing(companyfacts: dict, metric: str, end: date, as_of: date) -> dict | None:
    """Four quarters ending at `end`; failing that, the latest fiscal year."""
    quarters = [cell(companyfacts, metric, day, "quarter", as_of) for day in quarter_ends(end)]
    if all(quarters):
        return quarters[0] | {"value": sum(q["value"] for q in quarters), "how": "four_quarters"}
    year = fiscal_year(companyfacts, metric, end, as_of)
    return year and year | {"how": "fiscal_year"}


def latest_end(companyfacts: dict, as_of: date) -> date | None:
    """The latest balance-sheet date public at the cutoff; None when no periodic report was public."""
    reports = sd.calendar(companyfacts, as_of, 1)
    sheets = [f.end for f in sp.facts(companyfacts, "Assets", "USD") if f.filed <= as_of]
    return max(sheets) if sheets and reports else date.fromisoformat(reports[-1]["period_end"]) if reports else None


def filed(companyfacts: dict, as_of: date) -> dict:
    """Every metric of the current list that the issuer has filed, with its latest value at the cutoff.

    A flow is the latest quarter, or the latest fiscal year when the quarter is not filed on its own.
    """
    end, out = latest_end(companyfacts, as_of), {}
    for name, (kind, _, _) in sp.METRICS.items() if end else ():
        duration = "instant" if kind == "instant" else "quarter"
        found = cell(companyfacts, name, end, duration, as_of)
        if not found and kind != "instant":
            found, duration = fiscal_year(companyfacts, name, end, as_of), "year"
        if found:
            out[name] = {"value": found["value"], "period_end": found["period_end"], "duration": duration}
    return out


def cover(companyfacts: dict, concept: str, unit: str, as_of: date) -> dict | None:
    """The latest cover-page fact public at the cutoff."""
    rows = companyfacts.get("facts", {}).get("dei", {}).get(concept, {}).get("units", {}).get(unit, [])
    seen = [row for row in rows if row["filed"] <= as_of.isoformat()]
    if not seen:
        return None
    row = max(seen, key=lambda r: (r["filed"], r["end"]))
    return {"value": float(row["val"]), "period_end": row["end"], "filed": row["filed"], "accn": row["accn"],
            "how": "cover_page"}


def profile(companyfacts: dict, as_of: date) -> dict | None:
    """The issuer's statements as public at the cutoff; None when no periodic report was public."""
    reports, end = sd.calendar(companyfacts, as_of, 1), latest_end(companyfacts, as_of)
    if not end:
        return None
    year_ago = end - timedelta(days=365)
    quarter = {m: cell(companyfacts, m, end, "quarter", as_of) for m in QUARTER}
    year = {m: trailing(companyfacts, m, end, as_of) for m in TRAILING}
    balance = {m: cell(companyfacts, m, end, "instant", as_of) for m in BALANCE}
    balance["cover_shares"] = cover(companyfacts, "EntityCommonStockSharesOutstanding", "shares", as_of)
    balance["public_float"] = cover(companyfacts, "EntityPublicFloat", "USD", as_of)

    def share(top: str) -> float | None:    # only when both sides cover the same twelve months
        same = year[top] and year["revenue"] and year[top]["how"] == year["revenue"]["how"]
        return ratio(value(year, top), value(year, "revenue")) if same else None

    cash, flow, net = value(balance, "cash"), value(year, "operating_cash_flow"), value(year, "net_income")
    debts = [v for m in ("short_term_debt", "long_term_debt") if (v := value(balance, m)) is not None]
    free = flow - (value(year, "capex") or 0) if flow is not None else None
    # a burn rate only when the issuer also loses money: a profitable utility with heavy capital spending
    # has negative free cash flow and no runway problem
    burn = -free / 12 if free is not None and free < 0 and (net or 0) <= 0 else None
    counts = [found for m in ("cover_shares", "shares_outstanding") if (found := balance[m]) and found["value"] > 0]
    count = max(counts, key=lambda found: found["period_end"], default=None)
    shares = count and count["value"]
    before = {m: value({m: cell(companyfacts, m, year_ago, d, as_of)}, m)
              for m, d in (("revenue", "quarter"), ("shares_outstanding", "instant"))}
    growth = lambda now, then: now / then - 1 if now is not None and then else None
    return {
        "entity": companyfacts.get("entityName"), "report": reports[-1], "period_end": end.isoformat(),
        "quarter": quarter, "trailing": year, "balance": balance, "shares": shares,
        "shares_at": count and count["period_end"],
        "diluted": value(quarter, "diluted_shares") or shares, "tax_rate": TAX if (net or 0) > 0 else 0.0,
        "ratios": {
            "gross_margin": share("gross_profit"), "operating_margin": share("operating_income"),
            "net_margin": share("net_income"),
            # what one more dollar of revenue adds before tax: the latest quarter's gross margin, with operating
            # expenses held fixed, as research_app.earnings.operating_numbers does
            "incremental_margin": ratio(value(quarter, "gross_profit"), value(quarter, "revenue")) or share("gross_profit"),
            "revenue_growth": growth(value(quarter, "revenue"), before["revenue"]),
            "share_growth": growth(value(balance, "shares_outstanding"), before["shares_outstanding"]),
            "free_cash_flow": free, "debt": sum(debts) if debts else None,
            "net_debt": sum(debts) - cash if debts and cash is not None else None,
            "burn_per_month": burn, "runway_months": ratio(cash, burn),
        },
        "missing": sorted({m for group in (quarter, year, balance) for m, found in group.items() if found is None}),
    }


def frame(prof: dict, price: dict | None) -> dict:
    """Which valuation method fits the issuer, and its multiples when a price is supplied."""
    eps, net, revenue = (value(prof["trailing"], m) for m in ("eps_diluted", "net_income", "revenue"))
    ratios, shares = prof["ratios"], prof["shares"]
    method = ("pe" if (eps or 0) > 0 else "earnings" if (net or 0) > 0 else "ev_sales" if (revenue or 0) > 0
              else "cash_runway")
    out = {"method": method, "burn_per_month": ratios["burn_per_month"], "runway_months": ratios["runway_months"],
           "price": None, "market_cap": None, "enterprise_value": None}
    if not price or not shares:
        return out
    cap = price["price"] * shares
    enterprise = cap + ratios["net_debt"] if ratios["net_debt"] is not None else None
    burn, floated = ratios["burn_per_month"], value(prof["balance"], "public_float")
    floated = floated if floated and floated >= MIN_FLOAT else None
    out |= {
        "price": price, "market_cap": cap, "enterprise_value": enterprise,
        "pe": price["price"] / eps if (eps or 0) > 0 else None,
        "ev_to_sales": enterprise / revenue if enterprise is not None and (revenue or 0) > 0 else None,
        "free_cash_flow_yield": ratio(ratios["free_cash_flow"], cap),
        "dilution_to_fund_a_year": burn * 12 / cap if burn else None,
        "cap_to_public_float": ratio(cap, floated),
    }
    out["price_suspect"] = bool(floated) and not FLOAT_RANGE[0] <= cap / floated <= FLOAT_RANGE[1]
    return out


# ------------------------------------------------------------------ playbook zones as reported numbers


def baseline(companyfacts: dict, s: sp.Signpost, as_of: date) -> tuple[dict | None, str]:
    """The comparison value as public at the cutoff.

    When the comparison period itself is not filed yet, the latest filed value stands in and the status is
    `provisional`: the thresholds will move once that period is filed.
    """
    if s.baseline != "latest_known":
        found = sp.value(companyfacts, s.metric, sp.back(s.period_end, s.duration, s.baseline), s.duration,
                         sp.known(as_of))[1]
        if found:
            return found, "reported"
    found = sp.latest_known(companyfacts, s, as_of, s.period_end)
    return found, "missing" if not found else "latest_known" if s.baseline == "latest_known" else "provisional"


def thresholds(s: sp.Signpost, base: float | None) -> tuple[float | None, float | None]:
    """The reported values at which the signpost changes zone."""
    if s.band == "level":
        return s.lower, s.upper
    if base is None or (s.band == "relative" and base == 0):
        return None, None
    scale = abs(base) if s.band == "relative" else 1
    return base + s.lower * scale, base + s.upper * scale


def expected_filing(companyfacts: dict, period_end: date, as_of: date) -> str | None:
    """The period end plus the filing lag of the balance sheet one year earlier."""
    seen = [o for o in sp.observations(companyfacts, "total_assets", period_end - timedelta(days=365), "instant")
            if o.filed <= as_of]
    first = min(seen, key=lambda o: o.filed, default=None)
    return (period_end + (first.filed - first.end)).isoformat() if first else None


def effect(channel: str, delta: float, s: sp.Signpost, base: float, prof: dict, val: dict) -> dict:
    """What a change of `delta` in the channel's quantity, over the signpost's period, is worth."""
    ratios, shares, burn = prof["ratios"], prof["shares"], prof["ratios"]["burn_per_month"]
    price, cap = (val["price"] or {}).get("price"), val["market_cap"]
    out = {}
    if channel in ("revenue", "pretax", "net", "eps"):
        per_year = PER_YEAR[s.duration]
        eps_year, revenue_year = value(prof["trailing"], "eps_diluted"), value(prof["trailing"], "revenue")
        if channel == "revenue":
            out["revenue"] = delta
            out["share_of_trailing_revenue"] = ratio(delta * per_year, revenue_year)
            if price and val["enterprise_value"] and shares and revenue_year:   # EV/sales held constant
                out["per_share_at_ev_to_sales"] = delta * per_year / revenue_year * val["enterprise_value"] / shares
            margin = ratios["incremental_margin"]
            pretax = delta * margin if margin is not None else None
        else:
            pretax = delta if channel == "pretax" else None
        net = delta if channel == "net" else pretax * (1 - prof["tax_rate"]) if pretax is not None else None
        eps = delta if channel == "eps" else ratio(net, prof["diluted"])
        net_year = value(prof["trailing"], "net_income")
        out["net_income"] = net
        if eps is not None:
            out |= {"eps": eps, "eps_per_year": eps * per_year if per_year != 1 else None}
        if eps is not None and (eps_year or 0) > 0:     # P/E held constant: value moves by the same fraction as earnings
            out["share_of_trailing_eps"] = eps * per_year / eps_year
            if price:
                out["per_share_at_pe"] = eps * per_year / eps_year * price
        elif net is not None and (net_year or 0) > 0:
            out["share_of_trailing_net_income"] = net * per_year / net_year
    elif channel == "cash":
        out |= {"cash": delta, "per_share": ratio(delta, shares), "runway_months": ratio(delta, burn),
                "share_of_market_cap": ratio(delta, cap)}
    elif channel == "debt":
        out |= {"debt": delta, "per_share": ratio(delta, shares), "share_of_market_cap": ratio(delta, cap)}
    elif channel == "shares" and base:
        dilution = delta / base
        out |= {"dilution": dilution, "eps_at_same_income": -dilution / (1 + dilution) if dilution > -1 else None}
        if price:   # new shares sold at the current price
            out |= {"proceeds_at_price": delta * price, "runway_months": ratio(delta * price, burn)}
    return {key: found for key, found in out.items() if found is not None}


def signpost_row(companyfacts: dict, s: sp.Signpost, note: dict, as_of: date, now: date, prof: dict | None,
                 val: dict | None) -> dict:
    base, status = baseline(companyfacts, s, as_of)
    start = base["value"] if base else None
    low, high = thresholds(s, start)
    past = sp.history(companyfacts, s, as_of)
    settled = sp.resolve_signpost(companyfacts, s, as_of, now)
    final = (settled.get("baseline") or {}).get("value")     # the comparison value the settling filing reports
    edges = thresholds(s, final) if settled["status"] == "resolved" else (None, None)
    # An item that is listed only when it happens (a stock sale, a repayment, a charge) has no fact in a period
    # where it did not happen, so "none" can never settle. Say when the period's report is in without the line.
    report = (sp.value(companyfacts, "total_assets", s.period_end, "instant", sp.known(now))[1]
              if settled["status"] in ("pending", "not_reported") else None)
    found = single(s.metric, CHANNELS)
    reading = {"channel": found[0] if found else None}
    if found and prof and start is not None:
        reading |= {side: effect(found[0], found[1] * (edge - start), s, start, prof, val)
                    for side, edge in (("lower", low), ("upper", high)) if edge is not None}
        # the arithmetic can point the other way from the card: a forced spending cut lifts this quarter's earnings
        reading["against_stance"] = [
            side for side, zone in (("lower", "below"), ("upper", "above"))
            if (stance := getattr(s, f"stance_{zone}")) != "base"
            and (worth := reading.get(side, {}).get(MAIN.get(found[0]))) and (worth > 0) == (stance == "bear")]
    return {
        "metric": s.metric, "period_end": s.period_end.isoformat(), "duration": s.duration, "band": s.band,
        "baseline_method": s.baseline, "lower": s.lower, "upper": s.upper, "source_text": s.source_text, **note,
        "baseline": base and {"value": start, "period_end": base["period_end"], "filed": base["filed"],
                              "accn": base["parts"][0]["accn"]},
        "baseline_status": status, "thresholds": {"lower": low, "upper": high},
        "zones": {zone: {"stance": getattr(s, f"stance_{zone}"), "probability": getattr(s, f"p_{zone}"),
                         "history": past.count(zone)} for zone in sp.ZONES},
        "history_periods": len(past), "expected_filing": expected_filing(companyfacts, s.period_end, as_of),
        "deadline": settled["deadline"], "valuation": reading,
        "resolution": {key: settled.get(key) for key in ("status", "zone", "supports", "deviation",
                                                         "true_before_event")}
        | {"actual": (settled.get("actual") or {}).get("value"), "filed": (settled.get("actual") or {}).get("filed"),
           "baseline": final, "thresholds": {"lower": edges[0], "upper": edges[1]},
           "report_without_metric": report and report["filed"]},
    }


def stances(rows: list[dict]) -> dict:
    """For each stance, the zones that support it, signpost by signpost. Adjacent zones merge into one range."""
    out = {stance: [] for stance in STANCES}
    for index, row in enumerate(rows):
        low, high = row["thresholds"]["lower"], row["thresholds"]["upper"]
        for stance in STANCES:
            zones = [zone for zone in sp.ZONES if row["zones"][zone]["stance"] == stance]
            if zones:
                out[stance].append({
                    "signpost": index, "zones": zones,
                    "from": None if "below" in zones else low if "within" in zones else high,
                    "to": None if "above" in zones else high if "within" in zones else low,
                    "probability": sum(row["zones"][zone]["probability"] for zone in zones),
                    "history": sum(row["zones"][zone]["history"] for zone in zones)})
    return out


# ------------------------------------------------------------------ records for research_app.earnings


def dec(number: float, places: int = 2) -> Decimal:
    return Decimal(f"{number:.{places}f}")


def run_rate(prof: dict, period_end: date, lever: str) -> OperatingBaseline | None:
    """The latest filed quarter carried forward as the base of a forecast quarter, in the app's schema."""
    q = prof["quarter"]
    revenue, gross, operating, net = (value(q, m) for m in ("revenue", "gross_profit", "operating_income", "net_income"))
    if not revenue or revenue <= 0 or operating is None or not prof["diluted"]:
        return None
    if gross is None and lever != "opex":   # without gross profit, only a cost change can be carried
        return None
    margin = gross / revenue if gross is not None else 1.0
    opex = margin * revenue - operating
    if opex < 0 or margin > 1:
        return None
    other = net - operating * (1 - prof["tax_rate"]) if net is not None else 0
    filed = datetime.combine(date.fromisoformat(q["revenue"]["filed"]), time.min, timezone.utc)
    return OperatingBaseline(
        period_end=period_end, available_at=filed, segment_revenue={SEGMENT: dec(revenue)},
        gross_margin=dec(margin, 8), opex=dec(opex), tax_rate=dec(prof["tax_rate"]), other_after_tax=dec(other),
        diluted_shares=dec(prof["diluted"]), evidence_ids=[f"sec:{q['revenue']['accn']}"],
        method=f"最近一季（{q['revenue']['period_end']}）申報數延用為預測季基準"
               + ("" if gross is not None else "；公司未申報毛利，營業成本併入營業費用"))


def driver_links(event: dict, core_claim: str, card: dict, signposts: list[sp.Signpost], rows: list[dict],
                 prof: dict) -> list[dict]:
    """One link per signpost and stance, where the stance needs the metric to cross a threshold.

    Only an operating metric in a quarter has a lever in research_app.earnings. The change entered is the
    least the stance claims: from the baseline to the threshold. The effect is computed by the app's own
    `compile_driver`, so the numbers here are the ones the workbench would show.
    """
    out = []
    when = datetime.combine(date.fromisoformat(event["date"]), time.max, timezone.utc)
    for index, (s, row) in enumerate(zip(signposts, rows)):
        lever, start = single(s.metric, LEVERS), (row["baseline"] or {}).get("value")
        quarter = lever and s.duration == "quarter" and run_rate(prof, s.period_end, lever[0])
        if not quarter or start is None:
            continue
        for stance in ("bull", "bear"):
            zones = [zone for zone in sp.ZONES if row["zones"][zone]["stance"] == stance]
            if zones not in (["above"], ["below"]):
                continue
            edge = row["thresholds"]["upper" if zones == ["above"] else "lower"]
            delta = lever[1] * (edge - start)
            if lever[0] == "gross_margin":
                delta /= value(prof["quarter"], "revenue")
            amount = dec(delta, 8 if lever[0] == "gross_margin" else 2)
            if not amount:
                continue
            try:
                link = HypothesisDriverLink(
                    id=f"{event['id']}-s{index + 1}-{stance}", hypothesis_stance=stance, scenario=stance,
                    hypothesis_summary=core_claim, evidence_ids=quarter.evidence_ids, origin="model_draft",
                    assumption=f"{label(s.metric)}於 {s.period_end} 當季{'高於' if zones == ['above'] else '低於'}"
                               f" {amount_text(edge, s.metric)}（基準 {amount_text(start, s.metric)}），其餘項目維持最近一季水準",
                    public_check=s.source_text, falsifier=card.get("invalidation") or "路標落在其他區間",
                    impacts=[DriverImpact(period_end=s.period_end, metric=lever[0], delta=amount,
                                          segment=SEGMENT if lever[0] == "segment_revenue" else None)])
                plan = EarningsPlan(event_at=when, currency="USD", basis="US_GAAP", quarters=[quarter],
                                    driver_links=[link])
                audit = {link.id: {"effects": []}}
                earnings.compile_driver(plan, s.period_end, stance, audit, quarter, None, None)
            except ValueError as exc:   # the app refuses the change, for example expenses below zero
                out.append({"signpost": index, "stance": stance, "refused": str(exc).splitlines()[0]})
                continue
            out.append({"signpost": index, "stance": stance, "quarter": quarter.model_dump(mode="json"),
                        "link": link.model_dump(mode="json"), "effect": audit[link.id]["effects"][0]})
    return out


# ------------------------------------------------------------------ the dossier


@sw.vocabulary()
def build(ref: str, card: dict | None, event: dict, record: dict | None, companyfacts: dict, now: date,
          price: dict | None = None) -> dict:
    as_of = date.fromisoformat(event["date"])
    if price and date.fromisoformat(price["at"]) > as_of:
        raise ValueError(f"{ref}: the price is dated after the cutoff")
    prof = profile(companyfacts, as_of)
    val = frame(prof, price) if prof else None
    book = sd.playbook(record) if record else None
    signposts = sp.Playbook.model_validate(book).signposts if book else []
    notes = (record or {}).get("notes") or [{}] * len(signposts)     # a hand-written playbook carries none
    rows = [signpost_row(companyfacts, s, note, as_of, now, prof, val) for s, note in zip(signposts, notes)]
    links = driver_links(event, record["core_claim"], card or {}, signposts, rows, prof) if rows and prof else []
    status = record["status"] if record else "not_decomposed"
    gaps = []
    if status == "abstained":
        gaps.append(f"劇本無法用合併財報科目結算（{record['abstain_category']}：{record['abstain_reason']}），"
                    "卡片的預測與失效條件需要人工查核。")
    elif status != "translated":
        gaps.append({"not_decomposed": "這張卡片還沒有拆成劇本。", "invalid": "拆解結果未通過檢查，沒有劇本。",
                     "no_card": "這一格沒有產出卡片。"}[status])
    if not prof:
        gaps.append("截止日前沒有可用的 XBRL 定期報告，財報研究與估值讀法從缺。")
    else:
        if not price:
            gaps.append("未提供股價：估值讀法停在每股盈餘與百分比，沒有市值、倍數與每股價值。")
        elif not prof["shares"]:
            gaps.append("XBRL 沒有可用的流通股數（常見於多類別股份），無法由股價推得市值。")
        elif val["price_suspect"]:
            gaps.append(f"市值是最近申報公開流通市值的 {val['cap_to_public_float']:.1f} 倍，請確認股價未經分割調整。")
        if price and prof["shares"] and (as_of - date.fromisoformat(prof["shares_at"])).days > STALE:
            gaps.append(f"流通股數是 {prof['shares_at']} 的數字，距截止日超過 {STALE} 天；其後若有增發，市值會被低估。")
        if prof["ratios"]["debt"] is None:
            gaps.append("XBRL 沒有對應的借款科目，無法計算淨負債與企業價值；公司可能沒有借款，也可能用了其他科目。")
        if (as_of - date.fromisoformat(prof["period_end"])).days > STALE:
            gaps.append(f"最近一份可用的定期報告期末是 {prof['period_end']}，距截止日超過 {STALE} 天，可能缺少較新的申報。")
        if prof["missing"]:
            gaps.append("財報缺少：" + "、".join(label(m) for m in prof["missing"]) + "。")
    for index, row in enumerate(rows, 1):
        if row["baseline_status"] == "provisional":
            gaps.append(f"路標 {index} 的基準期尚未申報，門檻暫用最近已知值，該期申報後會變動。")
        if row["baseline_status"] == "missing":
            gaps.append(f"路標 {index} 找不到基準值，無法換算門檻。")
        if not row["valuation"]["channel"]:
            gaps.append(f"路標 {index} 的指標（{label(row['metric'])}）沒有對應的估值管道。")
        if row["expected_filing"] and row["expected_filing"] > row["deadline"] and row["resolution"]["status"] == "pending":
            gaps.append(f"路標 {index} 依去年的申報時差會在期限（{row['deadline']}）之後才申報，屆時會記為逾期。")
    if rows:
        gaps.append("產品的本益比估值（PEValuation）還需要事件前的年度 EPS 預估、原本益比與三種情境的倍數，"
                    "SEC 資料沒有這些數字，需由研究員填入。")
        gaps.append("部門別數字不在 companyfacts 內，只能結算合併數字。")
    return {
        "card": ref, "event": event["id"], "issuer": event["target"], "cik": event["cik"], "as_of": event["date"],
        "now": now.isoformat(), "source": event.get("url"), "hypothesis": card,
        "playbook": {"status": status, "core_claim": (record or {}).get("core_claim"),
                     "core_covered": (record or {}).get("core_covered"), "signposts": rows, "stances": stances(rows)},
        "financials": prof, "valuation": val, "earnings_links": links, "gaps": gaps,
    }


# ------------------------------------------------------------------ rendering (zh-TW)

LABELS = {
    "revenue": "營收", "gross_profit": "毛利", "operating_income": "營業利益", "net_income": "淨利",
    "eps_diluted": "稀釋每股盈餘", "interest_expense": "利息費用", "net_interest_income": "淨利息收入",
    "investment_income": "投資收益", "rd_expense": "研發費用", "sga_expense": "銷管費用",
    "operating_cash_flow": "營業現金流", "capex": "資本支出", "share_repurchase": "買回庫藏股",
    "diluted_shares": "稀釋加權股數", "cash": "現金及約當現金", "cash_and_restricted": "現金（含受限制現金）",
    "short_term_debt": "短期借款", "long_term_debt": "長期負債", "notes_payable_current": "一年內到期應付票據",
    "operating_lease_current": "流動租賃負債", "operating_lease_noncurrent": "非流動租賃負債",
    "shares_outstanding": "流通股數", "total_assets": "總資產", "fhlb_advances": "FHLB 借款",
    "investments_fair_value": "投資（公允價值）", "cover_shares": "封面頁流通股數", "public_float": "公開流通市值",
    "stock_issuance_proceeds": "發行股票所得", "debt_proceeds": "舉借債務所得", "debt_repayments": "償還借款",
    "financing_cash_flow": "融資現金流", "investing_cash_flow": "投資現金流", "acquisitions_paid": "併購支付現金",
    "dividends_paid": "支付股利", "cost_of_revenue": "營業成本", "operating_expenses": "營業費用",
    "restructuring_charges": "重組費用", "impairment_charges": "減損損失", "stock_compensation": "股份報酬費用",
    "depreciation": "折舊與攤銷", "pretax_income": "稅前損益", "income_tax": "所得稅費用",
    "stockholders_equity": "股東權益", "total_liabilities": "總負債", "inventory": "存貨", "receivables": "應收帳款",
    "deferred_revenue": "合約負債", "trust_assets": "信託帳戶資產", "fhlb_bonds": "FHLB 聯合債券",
    "fhlb_discount_notes": "FHLB 貼現票據",
}
UNITS = {"USD": "美元", "shares": "股", "USD/shares": "美元"}
CARD = {"mechanism": "機制", "condition": "成立條件", "prediction": "預測", "invalidation": "失效條件",
        "financial_effect": "財務影響", "baseline": "基準", "public_check": "今天可查"}
STANCE = {"bull": "多方", "base": "中性", "bear": "空方"}
ZONE = {"below": "低於", "within": "之間", "above": "高於"}
DURATION = {"quarter": "單季", "half": "半年", "nine_months": "前三季", "year": "全年", "instant": "期末餘額"}
BASELINE = {"reported": "", "latest_known": "（截止日最近已知值）", "provisional": "（基準期未申報，暫用最近已知值）",
            "missing": ""}
CHANNEL = {"revenue": "營收", "pretax": "稅前損益", "net": "淨利", "eps": "每股盈餘", "cash": "現金", "debt": "負債",
           "shares": "股數"}
METHOD = {"pe": "本益比：近四季稀釋每股盈餘為正。",
          "earnings": "盈餘變動比例：近四季淨利為正，但稀釋每股盈餘不為正或未申報（例如特別股股息高於淨利，或沒有公開交易的普通股）。",
          "ev_sales": "企業價值／營收：近四季每股盈餘不為正，本益比不適用。",
          "cash_runway": "現金可支應月數與稀釋：沒有營收，也沒有正的盈餘。"}
LEVER = {"segment_revenue": "營收", "gross_margin": "毛利率", "opex": "營業費用"}
STATUS = {"already_public": "截止日前已申報，不能結算", "pending": "尚未申報", "not_reported": "到期仍未申報",
          "late": "逾期才申報", "no_baseline": "缺基準，無法結算"}
# effect key -> (label, format)
EFFECTS = {"revenue": ("當期營收", "money"), "share_of_trailing_revenue": ("年化後占近四季營收", "percent"),
           "net_income": ("當期淨利", "money"), "share_of_trailing_net_income": ("年化後占近四季淨利", "percent"),
           "eps": ("當期每股盈餘", "each"), "eps_per_year": ("若持續，全年每股盈餘", "each"),
           "share_of_trailing_eps": ("年化後占近四季每股盈餘", "percent"),
           "per_share_at_pe": ("本益比不變下的每股價值", "each"),
           "per_share_at_ev_to_sales": ("企業價值／營收不變下的每股價值", "each"),
           "cash": ("現金", "money"), "debt": ("負債", "money"), "per_share": ("折合每股", "each"),
           "runway_months": ("可支應月數", "months"), "share_of_market_cap": ("占市值", "percent"),
           "dilution": ("股數", "percent"), "eps_at_same_income": ("獲利不變下的每股盈餘", "percent"),
           "proceeds_at_price": ("以現價發行可得", "money")}


def label(expression: str) -> str:
    return "".join({"+": "＋", "-": "－"}.get(token, LABELS.get(token, token)) for token in expression.split())


def number(amount: float | None, signed: bool = False) -> str:
    if amount is None:
        return "—"
    sign = "+" if signed and amount > 0 else ""
    for size, name in ((1e8, " 億"), (1e4, " 萬")):
        if abs(amount) >= size:
            return f"{sign}{amount / size:,.2f}{name}"
    return f"{sign}{amount:,.2f}"


def amount_text(amount: float | None, metric: str, signed: bool = False) -> str:
    if amount is None:
        return "—"
    return number(amount, signed) + UNITS[sp.METRICS[sp.terms(metric)[0][1]][1]]


def percent(fraction: float | None, signed: bool = False) -> str:
    return "—" if fraction is None else f"{fraction:{'+' if signed else ''}.1%}"


def effect_text(found: dict) -> str:
    formats = {"money": lambda v: number(v, True) + "美元", "each": lambda v: (f"{v:+,.3f}" if abs(v) >= .01 else f"{v:+.2g}") + " 美元",
               "percent": lambda v: percent(v, True), "months": lambda v: f"{v:+.1f} 個月"}
    return "；".join(f"{EFFECTS[key][0]} {formats[EFFECTS[key][1]](amount)}" for key, amount in found.items()) or "無法換算"


def zone_range(row: dict, zones: list[str]) -> str:
    low, high = (amount_text(row["thresholds"][side], row["metric"]) for side in ("lower", "upper"))
    return {("below",): f"低於 {low}", ("within",): f"在 {low} 至 {high} 之間", ("above",): f"高於 {high}",
            ("below", "within"): f"不高於 {high}", ("within", "above"): f"不低於 {low}",
            ("below", "above"): f"低於 {low} 或高於 {high}"}.get(tuple(zones), "任何結果")


@sw.vocabulary()
def render(d: dict) -> str:
    prof, val, book = d["financials"], d["valuation"], d["playbook"]
    lines = [f"# {d['issuer']}（{d['event']}）研究包", "",
             f"卡片 `{d['card']}`　截止日 {d['as_of']}　製表日 {d['now']}"
             + (f"　[事件公告]({d['source']})" if d["source"] else ""), "", "## 一、假說", ""]
    lines += [f"**{name}**　{(d['hypothesis'] or {}).get(field) or '—'}\n" for field, name in CARD.items()]
    lines += ["## 二、劇本", ""]
    if book["core_claim"]:
        lines += [f"核心主張：{book['core_claim']}", ""]
    if not book["signposts"]:
        lines += ["沒有可自動結算的路標，原因見「尚缺」。", ""]
    for index, row in enumerate(book["signposts"], 1):
        base, text = row["baseline"], lambda edge: amount_text(edge, row["metric"])
        lines += [f"### 路標 {index}：{label(row['metric'])}（{row['period_end']}，{DURATION[row['duration']]}）", "",
                  f"卡片原句：「{row['source_text']}」", "",
                  *([f"替代指標：清單沒有這句主張的對應科目，改看{label(row['metric'])}。它還會受這些因素影響：{row['confound']}", ""]
                    if row.get("origin") == "proxy" else []),
                  f"基準：{text(base['value']) if base else '—'}"
                  + (f"，{base['period_end']} 期，{base['filed']} 申報" if base else "") + BASELINE[row["baseline_status"]]
                  + ("。門檻取自卡片。" if row.get("magnitude_from_card") else "。卡片沒有寫幅度，門檻用預設帶寬。")
                  + ("" if row.get("carries_core") else "這個路標不直接檢驗核心機制。"), "",
                  f"| 區間 | 申報數字 | 支持 | 機率（依方向的固定規則） | 公司過去 {row['history_periods']} 期落點 |",
                  "|---|---|---|---|---|"]
        lines += [f"| {ZONE[zone]} | {zone_range(row, [zone])} | {STANCE[row['zones'][zone]['stance']]} "
                  f"| {row['zones'][zone]['probability']:.0%} | {row['zones'][zone]['history']} |" for zone in sp.ZONES]
        settled = row["resolution"]
        moved = settled["status"] == "resolved" and settled["baseline"] != (base or {}).get("value")
        result = ((f"基準期實際申報 {text(settled['baseline'])}，門檻改為 {text(settled['thresholds']['lower'])} 與 "
                   f"{text(settled['thresholds']['upper'])}；" if moved else "")
                  + f"{settled['filed']} 申報 {text(settled['actual'])}，落在「{ZONE[settled['zone']]}」，"
                  f"支持{STANCE[settled['supports']]}" + ("（事件前已成立）" if settled["true_before_event"] else "")
                  if settled["status"] == "resolved" else STATUS[settled["status"]] + (
                      f"；該期財報已於 {settled['report_without_metric']} 申報，但讀不到這個科目的當期數字。"
                      "只在發生時才列示的項目，這通常代表金額為零；這裡不自動結算"
                      if settled.get("report_without_metric") else ""))
        lines += ["", f"預計申報 {row['expected_filing'] or '—'}，最晚 {row['deadline']}。結算：{result}。", ""]
    if book["signposts"]:
        lines += ["### 三種立場各自需要看到什麼", ""]
        for stance in STANCES:
            parts = [f"路標 {p['signpost'] + 1} {label((row := book['signposts'][p['signpost']])['metric'])}"
                     f"{zone_range(row, p['zones'])}（機率 {p['probability']:.0%}，"
                     f"過去 {row['history_periods']} 期中 {p['history']} 期）" for p in book["stances"][stance]]
            lines.append(f"- **{STANCE[stance]}**：{'；'.join(parts) or '沒有路標支持這個立場'}")
        lines.append("")
    lines += ["## 三、財報研究", ""]
    if not prof:
        lines += ["截止日前沒有可用的 XBRL 定期報告。", ""]
    else:
        report, ratios = prof["report"], prof["ratios"]
        lines += [f"{prof['entity'] or d['issuer']}，截止日前最近一份定期報告：{report['form']} {report['fiscal']}，"
                  f"期末 {prof['period_end']}，{report['filed']} 申報。下列數字都是截止日當時已公開的版本。", "",
                  "| 項目 | 最近一季 | 近十二個月 | 申報文件 |", "|---|---|---|---|"]
        for metric in QUARTER:
            q, year = prof["quarter"].get(metric), prof["trailing"].get(metric)
            if q or year:
                basis = "（最近會計年度）" if year and year["how"] == "fiscal_year" else ""
                lines.append(f"| {LABELS[metric]} | {amount_text(value(prof['quarter'], metric), metric)} "
                             f"| {amount_text(value(prof['trailing'], metric), metric) if metric in TRAILING else '—'}{basis} "
                             f"| {(q or year)['accn']} |")
        lines += ["", f"| 資產負債（{prof['period_end']}） | 金額 | 申報文件 |", "|---|---|---|"]
        lines += [f"| {LABELS[metric]} | {number(found['value'])}{'美元' if metric not in ('shares_outstanding', 'cover_shares') else '股'}"
                  f"{'（' + found['period_end'] + '）' if found['how'] == 'cover_page' else ''} | {found['accn']} |"
                  for metric, found in prof["balance"].items() if found]
        facts = [("毛利率", percent(ratios["gross_margin"])), ("營業利益率", percent(ratios["operating_margin"])),
                 ("淨利率", percent(ratios["net_margin"])), ("單季營收年增", percent(ratios["revenue_growth"], True)),
                 ("流通股數年增", percent(ratios["share_growth"], True)),
                 ("近十二個月自由現金流", number(ratios["free_cash_flow"]) + "美元" if ratios["free_cash_flow"] is not None else "—"),
                 ("淨負債", number(ratios["net_debt"]) + "美元" if ratios["net_debt"] is not None else "—"),
                 ("每月淨流出", number(ratios["burn_per_month"]) + "美元" if ratios["burn_per_month"] else "—"),
                 ("現金可支應", f"{ratios['runway_months']:.1f} 個月" if ratios["runway_months"] is not None else "—")]
        lines += ["", "、".join(f"{name} {found}" for name, found in facts if found != "—") + "。", ""]
    lines += ["## 四、估值銜接", ""]
    if val:
        lines += [f"適用方法：{METHOD[val['method']]}", ""]
        if not book["signposts"]:
            lines += ["沒有路標，因此沒有門檻可以換算；公司的財報數字見上一節。", ""]
        if val["price"]:
            multiples = [("本益比", val.get("pe"), "{:.1f} 倍"), ("企業價值／營收", val.get("ev_to_sales"), "{:.2f} 倍"),
                         ("自由現金流殖利率", val.get("free_cash_flow_yield"), "{:+.1%}"),
                         ("支應一年淨流出需增發", val.get("dilution_to_fund_a_year"), "{:.1%}")]
            lines += [f"股價 {val['price']['price']:,.2f} 美元（{val['price']['at']}，{val['price']['source']}），"
                      f"市值 {number(val['market_cap'])}美元，企業價值 {number(val['enterprise_value'])}美元。"
                      + "、".join(f"{name} {form.format(found)}" for name, found, form in multiples if found is not None)
                      + "。", ""]
        for index, row in enumerate(book["signposts"], 1):
            reading = row["valuation"]
            if not reading["channel"]:
                continue
            lines.append(f"- 路標 {index}（{CHANNEL[reading['channel']]}管道），由基準走到門檻的差額：")
            lines += [f"  - 到「{ZONE[zone]}」的門檻：{effect_text(reading[side])}"
                      + ("。**換算的方向與卡片的立場相反**，卡片的理由不在這筆金額本身" if side in reading.get("against_stance", ()) else "")
                      for side, zone in (("lower", "below"), ("upper", "above")) if side in reading]
        if book["signposts"]:
            lines += ["", f"換算規則：營收增額以最近一季毛利率落到稅前，營業費用不變；稅前變動在近四季獲利為正時扣 {TAX:.0%} 稅，"
                      "否則不計稅；除以最近一季稀釋加權股數。「若持續」把單期差額乘上一年的期數。這些是門檻的敏感度，不是目標價。", ""]
        ready = [row for row in d["earnings_links"] if "link" in row]
        if ready:
            lines += ["可直接放進產品估值程式（`research_app.earnings`）的草稿，影響數由該程式計算：", "",
                      "| 路標 | 情境 | 輸入 | 單季營收 | 單季營業利益 | 單季淨利 | 單季每股盈餘 |", "|---|---|---|---|---|---|---|"]
            for row in ready:
                impact, found = row["link"]["impacts"][0], row["effect"]
                entered = (percent(float(impact["delta"]), True) if impact["metric"] == "gross_margin"
                           else number(float(impact["delta"]), True) + "美元")
                lines.append(f"| {row['signpost'] + 1} | {STANCE[row['stance']]} | {LEVER[impact['metric']]} {entered} "
                             f"| {number(float(found['revenue']), True)} | {number(float(found['operating_income']), True)} "
                             f"| {number(float(found['net_income']), True)} | {float(found['eps']):+,.3f} |")
            lines.append("")
        lines += [f"- 路標 {row['signpost'] + 1} {STANCE[row['stance']]}：產品估值程式拒絕這個變動（{row['refused']}）"
                  for row in d["earnings_links"] if "refused" in row]
    else:
        lines += ["沒有財報數字，無法提供估值讀法。", ""]
    lines += ["", "## 五、尚缺", ""] + [f"- {gap}" for gap in d["gaps"]] + [""]
    return "\n".join(lines)


# ------------------------------------------------------------------ command line


def card_refs(root: Path, run: str, arm: str, backbones: list[str] | None) -> list[str]:
    stems = sorted(path.stem for path in (root / ev.OUTPUT / run / "cards").glob(f"*-{arm}.json"))
    return [f"{run}/{stem}" for stem in stems if not backbones or stem.split("-")[1] in backbones]


def summarize(dossiers: list[dict]) -> dict:
    rows = [row for d in dossiers for row in d["playbook"]["signposts"]]
    count = lambda test: sum(bool(test(d)) for d in dossiers)
    statuses = {}
    for row in rows:
        statuses[row["resolution"]["status"]] = statuses.get(row["resolution"]["status"], 0) + 1
    return {
        "cards": len(dossiers), "with_financials": count(lambda d: d["financials"]),
        "with_playbook": count(lambda d: d["playbook"]["signposts"]),
        "playbook_status": {s: count(lambda d: d["playbook"]["status"] == s)
                            for s in sorted({d["playbook"]["status"] for d in dossiers})},
        "signposts": len(rows), "proxy_signposts": sum(row.get("origin") == "proxy" for row in rows),
        "resolution": statuses,
        "report_without_metric": sum(bool(row["resolution"].get("report_without_metric")) for row in rows),
        "with_valuation_reading": count(lambda d: any("lower" in r["valuation"] or "upper" in r["valuation"]
                                                      for r in d["playbook"]["signposts"])),
        "with_price": count(lambda d: (d["valuation"] or {}).get("price")),
        "with_earnings_links": count(lambda d: any("link" in row for row in d["earnings_links"])),
        "methods": {m: count(lambda d: (d["valuation"] or {}).get("method") == m) for m in METHOD},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("decompose", "write", "build"))
    parser.add_argument("--study", required=True, choices=ev.STUDIES)
    parser.add_argument("--run", help="the folder under output/economic-generation-eval holding the cards")
    parser.add_argument("--arm")
    parser.add_argument("--cards", type=Path, help="a JSON list of card references, instead of --run and --arm")
    parser.add_argument("--backbones", help="comma-separated; default is every backbone in the folder")
    parser.add_argument("--root", type=Path, default=Path("."), help="where output/ lives")
    parser.add_argument("--events-root", type=Path, help="where the study's events are sealed; default --root")
    parser.add_argument("--output", type=Path, help="default: <root>/output/stance-dossier/<run>-<arm>, or the "
                                                     "name of the --cards file")
    parser.add_argument("--playbooks", type=Path, help="folder of decomposer records; default: <output>/playbooks")
    parser.add_argument("--cache", type=Path, help="companyfacts folder; default: <root>/output/stance-playbook/companyfacts")
    parser.add_argument("--prices", type=Path, help='JSON: {event id: {"price": 12.3, "at": "2024-07-01", "source": "..."}}')
    parser.add_argument("--written", action="store_true", help="build from the writer's records, in <...>-written")
    parser.add_argument("--now", type=date.fromisoformat, default=date.today())
    parser.add_argument("--model", default=sd.MODEL)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-calls", type=int)
    args = parser.parse_args()
    if not args.cards and not (args.run and args.arm):
        parser.error("give --cards, or --run and --arm")
    refs = (json.loads(args.cards.read_text()) if args.cards else
            card_refs(args.root, args.run, args.arm, args.backbones.split(",") if args.backbones else None))
    tag = (args.cards.stem if args.cards else f"{args.run}-{args.arm}") + (
        "-written" if args.command == "write" or args.written else "")
    out = args.output or args.root / OUTPUT / tag
    cache = args.cache or args.root / sp.CACHE
    events = {e["id"]: e for e in ev.load_events(args.events_root or args.root, args.study)[0]}
    name = lambda ref: ref.replace("/", "--")
    event_of = lambda ref: events[ref.split("/")[1].split("-")[0]]
    if args.command in ("decompose", "write"):
        store = ev.Store(out, transport=ev.route, max_calls=args.max_calls)
        (out / "playbooks").mkdir(exist_ok=True)

        def record(ref: str) -> dict:
            event = event_of(ref)
            if args.command == "decompose":
                return sd.decompose(store, args.root, ref, event, cache, args.model)
            facts, as_of = sp.cache_path(cache, event["cik"]), date.fromisoformat(event["date"])
            facts = json.loads(facts.read_text()) if facts.exists() else {}
            return sw.write(store, ref, json.loads(sd.card_path(args.root, ref).read_text())["card"], event,
                            sd.calendar(facts, as_of), filed(facts, as_of), args.model)

        def one(_, ref: str) -> None:
            try:
                store.write(f"playbooks/{name(ref)}.json", record(ref))
            except Exception:
                pass    # logged in the ledger; a later run retries it

        seed = hashlib.sha256(b"stance-dossier").hexdigest()
        if args.command == "write":     # one block around the batch: leaving it removes the list for every worker
            with sw.vocabulary():
                ev.dispatch(store, one, [(ref,) for ref in refs], args.workers, seed)
        else:
            ev.dispatch(store, one, [(ref,) for ref in refs], args.workers, seed)
        done = [json.loads(p.read_text())["status"] for p in sorted((out / "playbooks").glob("*.json"))]
        print(json.dumps(sd.spend(out) | {"cards": len(refs), "status": {s: done.count(s) for s in sorted(set(done))}},
                         indent=1))
        return
    prices = json.loads(args.prices.read_text()) if args.prices else {}
    folder = args.playbooks or out / "playbooks"
    (out / "dossiers").mkdir(parents=True, exist_ok=True)
    dossiers = []
    for ref in refs:
        event = event_of(ref)
        record = folder / f"{name(ref)}.json"
        facts = sp.cache_path(cache, event["cik"])
        dossier = build(ref, json.loads(sd.card_path(args.root, ref).read_text())["card"], event,
                        json.loads(record.read_text()) if record.exists() else None,
                        json.loads(facts.read_text()) if facts.exists() else {}, args.now, prices.get(event["id"]))
        (out / "dossiers" / f"{name(ref)}.json").write_text(json.dumps(dossier, ensure_ascii=False, indent=1))
        (out / "dossiers" / f"{name(ref)}.md").write_text(render(dossier))
        dossiers.append(dossier)
    summary = summarize(dossiers)
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
