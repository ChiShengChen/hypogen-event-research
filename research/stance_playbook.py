"""Stance playbooks: hypothesis cards translated into signposts that SEC XBRL data can settle.

A playbook turns one hypothesis card into up to three signposts, or records why it cannot. A signpost names
a financial-statement metric for one period, a baseline, and three zones around that baseline (below,
within, above). It gives a probability for each zone and says which stance (bull, base, bear) each zone
supports.

Resolution reads the SEC companyfacts file of the issuer. The actual value is the first one reported after
the card's cutoff. If a value for that period was already public at the cutoff, the signpost cannot be
scored. Scoring uses the ranked probability score over the three ordered zones. It is compared with
uniform probabilities and with the zone frequencies of the issuer's own history, as known at the cutoff.

    SEC_USER_AGENT="Name contact@example.com" python -m research.stance_playbook fetch --playbooks P.json
    python -m research.stance_playbook resolve --playbooks P.json --now 2026-12-09 --out DIR
"""
from __future__ import annotations

import argparse
import json
import os
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from research_app.schema import Nonempty, Schema

CACHE = Path("output/stance-playbook/companyfacts")
URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{:010d}.json"

# metric: (period kind, unit, us-gaap concepts in priority order). A period takes the first concept that
# reports it, so an issuer that moved from Revenues to RevenueFromContractWithCustomer... still resolves.
METRICS = {
    "revenue": ("duration", "USD", ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                                    "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet")),
    "gross_profit": ("duration", "USD", ("GrossProfit",)),
    "operating_income": ("duration", "USD", ("OperatingIncomeLoss",)),
    "net_income": ("duration", "USD", ("NetIncomeLoss", "ProfitLoss")),
    "eps_diluted": ("duration", "USD/shares", ("EarningsPerShareDiluted",)),
    "interest_expense": ("duration", "USD", ("InterestExpense", "InterestExpenseDebt", "InterestExpenseNonoperating")),
    "net_interest_income": ("duration", "USD", ("InterestIncomeExpenseNet",)),
    "investment_income": ("duration", "USD", ("GrossInvestmentIncomeOperating", "InvestmentIncomeInterestAndDividend")),
    "rd_expense": ("duration", "USD", ("ResearchAndDevelopmentExpense",
                                       "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost")),
    "sga_expense": ("duration", "USD", ("SellingGeneralAndAdministrativeExpense", "GeneralAndAdministrativeExpense")),
    "operating_cash_flow": ("duration", "USD", ("NetCashProvidedByUsedInOperatingActivities",)),
    "capex": ("duration", "USD", ("PaymentsToAcquirePropertyPlantAndEquipment",)),
    "share_repurchase": ("duration", "USD", ("PaymentsForRepurchaseOfCommonStock",)),
    "diluted_shares": ("duration", "shares", ("WeightedAverageNumberOfDilutedSharesOutstanding",)),
    "cash": ("instant", "USD", ("CashAndCashEquivalentsAtCarryingValue", "Cash")),
    "cash_and_restricted": ("instant", "USD", ("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
                                               "CashAndCashEquivalentsAtCarryingValue")),
    "short_term_debt": ("instant", "USD", ("ShortTermBorrowings", "CommercialPaper", "OtherShortTermBorrowings",
                                           "DebtCurrent")),
    "long_term_debt": ("instant", "USD", ("LongTermDebt", "LongTermDebtNoncurrent",
                                          "LongTermDebtAndCapitalLeaseObligations")),
    "notes_payable_current": ("instant", "USD", ("NotesPayableCurrent", "NotesPayableRelatedPartiesClassifiedCurrent")),
    "operating_lease_current": ("instant", "USD", ("OperatingLeaseLiabilityCurrent",)),
    "operating_lease_noncurrent": ("instant", "USD", ("OperatingLeaseLiabilityNoncurrent",)),
    "shares_outstanding": ("instant", "shares", ("CommonStockSharesOutstanding",)),
    "total_assets": ("instant", "USD", ("Assets",)),
    "fhlb_advances": ("instant", "USD", ("FederalHomeLoanBankAdvances",)),
    "investments_fair_value": ("instant", "USD", ("InvestmentOwnedAtFairValue",)),
}
SPANS = {"quarter": (80, 100), "half": (170, 195), "nine_months": (260, 285), "year": (350, 380)}
PREVIOUS = {"half": "quarter", "nine_months": "half", "year": "nine_months"}
STEP = {"quarter": 91, "instant": 91, "half": 365, "nine_months": 365, "year": 365}
TOLERANCE = 10      # days; covers 52/53-week fiscal calendars
DEADLINE = 100      # default days from period end to the latest filing that still counts
HISTORY = 8         # past periods for the reference distribution
MIN_HISTORY = 4
ZONES = ("below", "within", "above")

Stance = Literal["bull", "base", "bear"]


class Signpost(Schema):
    metric: Nonempty            # a metric, or a sum and difference of metrics: "revenue - interest_expense"
    period_end: date
    duration: Literal["quarter", "half", "nine_months", "year", "instant"]
    baseline: Literal["prior_period", "year_ago", "latest_known"]
    band: Literal["relative", "change", "level"]
    lower: float
    upper: float
    p_below: float = Field(ge=0, le=1)
    p_within: float = Field(ge=0, le=1)
    p_above: float = Field(ge=0, le=1)
    stance_below: Stance
    stance_within: Stance
    stance_above: Stance
    deadline: date | None = None
    source_text: Nonempty       # the card sentence this signpost translates

    @model_validator(mode="after")
    def check(self):
        if self.lower > self.upper:
            raise ValueError("lower must not exceed upper")
        if abs(self.p_below + self.p_within + self.p_above - 1) > 1e-6:
            raise ValueError("zone probabilities must sum to 1")
        kinds = {METRICS[name][0] for _, name in terms(self.metric)}
        if kinds != {"instant" if self.duration == "instant" else "duration"}:
            raise ValueError(f"{self.metric} does not fit a {self.duration} period")
        if self.baseline == "prior_period" and self.duration in ("half", "nine_months"):
            raise ValueError("a half or nine-month period has no prior period; use year_ago")
        return self


class Playbook(Schema):
    card: Nonempty
    event: Nonempty
    cik: Nonempty
    as_of: date
    core_claim: Nonempty
    signposts: list[Signpost] = Field(default_factory=list, max_length=3)
    abstain_reason: Nonempty | None = None

    @model_validator(mode="after")
    def check(self):
        if bool(self.signposts) == bool(self.abstain_reason):
            raise ValueError("give signposts or an abstain reason, not both or neither")
        return self


def terms(expression: str) -> list[tuple[int, str]]:
    tokens = expression.split()
    if len(tokens) % 2 == 0 or any(op not in "+-" for op in tokens[1::2]):
        raise ValueError(f"cannot read metric expression {expression!r}")
    out = [(1, tokens[0])] + [(1 if op == "+" else -1, name) for op, name in zip(tokens[1::2], tokens[2::2])]
    unknown = [name for _, name in out if name not in METRICS]
    if unknown:
        raise ValueError(f"unknown metrics: {unknown}")
    if len({METRICS[name][1] for _, name in out}) > 1:
        raise ValueError(f"{expression} mixes units")
    return out


@dataclass(frozen=True)
class Fact:
    concept: str
    start: date | None
    end: date
    value: float
    filed: date
    accn: str
    form: str


@dataclass(frozen=True)
class Obs:
    value: float
    filed: date
    accn: str
    concept: str
    how: str
    end: date


def facts(companyfacts: dict, concept: str, unit: str) -> list[Fact]:
    rows = companyfacts.get("facts", {}).get("us-gaap", {}).get(concept, {}).get("units", {}).get(unit, [])
    return [Fact(concept, date.fromisoformat(r["start"]) if r.get("start") else None, date.fromisoformat(r["end"]),
                 float(r["val"]), date.fromisoformat(r["filed"]), r["accn"], r.get("form", "")) for r in rows]


def span(fact: Fact) -> str | None:
    if fact.start is None:
        return "instant"
    days = (fact.end - fact.start).days
    return next((name for name, (low, high) in SPANS.items() if low <= days <= high), None)


def near(day: date, target: date) -> bool:
    return abs((day - target).days) <= TOLERANCE


def observations(companyfacts: dict, metric: str, end: date, duration: str) -> list[Obs]:
    """Every reported version of one metric for one period, one per filing.

    A filing that reports several of the metric's concepts counts once, under the concept listed first, so
    an issuer that switched concepts keeps its original report. A quarter that a filing reports only as a
    year-to-date total comes from the difference with the shorter year-to-date total that has the same start.
    """
    _, unit, concepts = METRICS[metric]
    found: dict[str, Obs] = {}
    for concept in concepts:
        rows = facts(companyfacts, concept, unit)
        direct = [Obs(f.value, f.filed, f.accn, concept, "direct", f.end) for f in rows
                  if near(f.end, end) and span(f) == duration]
        derived = []
        for ytd in rows:
            prior_span = PREVIOUS.get(span(ytd))
            if duration != "quarter" or not near(ytd.end, end) or not prior_span:
                continue
            # A later restatement must not change a quarter derived from this filing.
            prev = max((p for p in rows if p.start == ytd.start and span(p) == prior_span and p.filed <= ytd.filed),
                       key=lambda p: (p.filed, p.accn == ytd.accn, p.accn), default=None)
            if prev:
                derived.append(Obs(ytd.value - prev.value, ytd.filed, ytd.accn, concept,
                                   f"{span(ytd)} minus {prior_span}", ytd.end))
        for obs in direct + derived:
            found.setdefault(obs.accn, obs)
    return list(found.values())


def known_at(obs: list[Obs], when: date) -> Obs | None:
    """The latest version public by `when`."""
    seen = [o for o in obs if o.filed <= when]
    return max(seen, key=lambda o: o.filed) if seen else None


def first_after(obs: list[Obs], cutoff: date) -> tuple[str, Obs | None]:
    if any(o.filed <= cutoff for o in obs):
        return "already_public", None
    return ("reported", min(obs, key=lambda o: o.filed)) if obs else ("missing", None)


def value(companyfacts: dict, expression: str, end: date, duration: str, pick) -> tuple[str, dict | None]:
    """Combine the picked version of each term. `pick` maps observations to (status, Obs)."""
    total, parts = 0.0, []
    for sign, name in terms(expression):
        status, obs = pick(observations(companyfacts, name, end, duration))
        if obs is None:
            return status, None
        total += sign * obs.value
        parts.append({"metric": name, "sign": sign, "value": obs.value, "filed": obs.filed.isoformat(),
                      "accn": obs.accn, "concept": obs.concept, "how": obs.how,
                      "end": obs.end.isoformat()})
    return "reported", {"value": total, "filed": max(p["filed"] for p in parts), "period_end": parts[0]["end"],
                        "parts": parts}


def known(when: date):
    return lambda obs: ("reported", o) if (o := known_at(obs, when)) else ("missing", None)


def back(end: date, duration: str, method: str, steps: int = 1) -> date:
    days = 365 if method == "year_ago" else STEP[duration]
    return end - timedelta(days=days * steps)


def latest_known(companyfacts: dict, sp: Signpost, as_of: date, before: date) -> dict | None:
    for step in range(1, HISTORY + 1):
        status, found = value(companyfacts, sp.metric, back(before, sp.duration, "prior_period", step), sp.duration,
                              known(as_of))
        if found:
            return found
    return None


def deviation(sp: Signpost, actual: float, base: float | None) -> float | None:
    if sp.band == "level":
        return actual
    if base is None or (sp.band == "relative" and base == 0):
        return None
    return actual - base if sp.band == "change" else (actual - base) / abs(base)


def zone(sp: Signpost, dev: float) -> str:
    return "below" if dev < sp.lower else "above" if dev > sp.upper else "within"


def rps(probs: tuple[float, float, float], outcome: str) -> float:
    """Ranked probability score over three ordered zones; 0 is perfect, uniform scores at least 1/9."""
    hit = [1.0 if z == outcome else 0.0 for z in ZONES]
    cumulative = [(probs[0], hit[0]), (probs[0] + probs[1], hit[0] + hit[1])]
    return sum((f - o) ** 2 for f, o in cumulative) / 2


def history(companyfacts: dict, sp: Signpost, as_of: date) -> list[str]:
    """Zones the same baseline rule would have produced on past periods, using only what was public at as_of."""
    method = "prior_period" if sp.baseline == "latest_known" else sp.baseline
    zones = []
    for step in range(1, HISTORY + 1):
        end = back(sp.period_end, sp.duration, "prior_period" if sp.duration in ("quarter", "instant") else "year_ago",
                   step)
        _, now = value(companyfacts, sp.metric, end, sp.duration, known(as_of))
        _, base = value(companyfacts, sp.metric, back(end, sp.duration, method), sp.duration, known(as_of))
        if now is None:
            continue
        dev = deviation(sp, now["value"], base["value"] if base else None)
        if dev is not None:
            zones.append(zone(sp, dev))
    return zones


def resolve_signpost(companyfacts: dict, sp: Signpost, as_of: date, now: date) -> dict:
    deadline = sp.deadline or sp.period_end + timedelta(days=DEADLINE)
    row = {"metric": sp.metric, "period_end": sp.period_end.isoformat(), "duration": sp.duration,
           "baseline_method": sp.baseline, "band": sp.band, "lower": sp.lower, "upper": sp.upper,
           "probs": [sp.p_below, sp.p_within, sp.p_above], "deadline": deadline.isoformat(),
           "stances": {"below": sp.stance_below, "within": sp.stance_within, "above": sp.stance_above}}
    if now < as_of:
        raise ValueError("replay date precedes the event cutoff")
    status, actual = value(companyfacts, sp.metric, sp.period_end, sp.duration,
                           lambda obs: first_after([o for o in obs if o.filed <= now], as_of))
    if status == "already_public":
        return row | {"status": "already_public"}
    if actual is None:
        return row | {"status": "pending" if now <= deadline else "not_reported"}
    if date.fromisoformat(actual["filed"]) > deadline:
        return row | {"status": "late", "actual": actual}
    if sp.baseline == "latest_known":
        base = latest_known(companyfacts, sp, as_of, sp.period_end)
    else:  # the comparison period as reported by the filing that settles the signpost
        _, base = value(companyfacts, sp.metric, back(sp.period_end, sp.duration, sp.baseline), sp.duration,
                        known(date.fromisoformat(actual["filed"])))
    dev = deviation(sp, actual["value"], base["value"] if base else None)
    if dev is None:
        return row | {"status": "no_baseline", "actual": actual, "baseline": base}
    outcome = zone(sp, dev)
    # Where the signpost lands if nothing changes from the baseline. A level band whose baseline already sits in
    # the most likely zone was true before the event, so it tests nothing about the event.
    status_quo = zone(sp, deviation(sp, base["value"], base["value"]) if base else 0.0)
    probs = (sp.p_below, sp.p_within, sp.p_above)
    favoured = ZONES[probs.index(max(probs))]
    past = history(companyfacts, sp, as_of)
    if len(past) >= MIN_HISTORY:
        reference = tuple((past.count(z) + 1) / (len(past) + 3) for z in ZONES)
    else:
        reference = None
    concepts = {p["concept"] for p in actual["parts"]} ^ {p["concept"] for p in (base or {}).get("parts", [])}
    return row | {
        "status": "resolved", "actual": actual, "baseline": base, "deviation": dev, "zone": outcome,
        "supports": row["stances"][outcome], "rps": rps(probs, outcome), "status_quo_zone": status_quo,
        "true_before_event": sp.band == "level" and status_quo == favoured, "rps_uniform": rps((1 / 3,) * 3, outcome),
        "history_zones": past, "reference": reference, "rps_history": rps(reference, outcome) if reference else None,
        "concept_changed": bool(base) and bool(concepts),
    }


def load_playbooks(path: Path) -> list[Playbook]:
    return [Playbook.model_validate(row) for row in json.loads(path.read_text())["playbooks"]]


def cache_path(cache: Path, cik: str) -> Path:
    return cache / f"CIK{int(cik):010d}.json"


def resolve_all(playbooks: list[Playbook], cache: Path, now: date) -> list[dict]:
    out = []
    for pb in playbooks:
        entry = {"card": pb.card, "event": pb.event, "cik": pb.cik, "as_of": pb.as_of.isoformat(),
                 "core_claim": pb.core_claim, "abstain_reason": pb.abstain_reason, "signposts": []}
        if pb.signposts:
            path = cache_path(cache, pb.cik)
            companyfacts = json.loads(path.read_text()) if path.exists() else {}
            entry["entity"] = companyfacts.get("entityName")
            entry["signposts"] = [resolve_signpost(companyfacts, sp, pb.as_of, now) | {"source_text": sp.source_text}
                                  for sp in pb.signposts]
        out.append(entry)
    return out


def summarize(results: list[dict]) -> dict:
    signposts = [sp for r in results for sp in r["signposts"]]
    resolved = [sp for sp in signposts if sp["status"] == "resolved"]
    with_history = [sp for sp in resolved if sp["rps_history"] is not None]

    def mean(rows, key):
        return sum(r[key] for r in rows) / len(rows) if rows else None

    def skill(rows, key):
        ref = mean(rows, key)
        return 1 - mean(rows, "rps") / ref if rows and ref else None

    statuses = {}
    for sp in signposts:
        statuses[sp["status"]] = statuses.get(sp["status"], 0) + 1
    return {
        "cards": len(results), "translated": sum(bool(r["signposts"]) for r in results),
        "abstained": sum(bool(r["abstain_reason"]) for r in results), "signposts": len(signposts),
        "statuses": statuses, "resolved": len(resolved),
        "mean_rps": mean(resolved, "rps"), "mean_rps_uniform": mean(resolved, "rps_uniform"),
        "skill_vs_uniform": skill(resolved, "rps_uniform"),
        "with_history": len(with_history), "skill_vs_history": skill(with_history, "rps_history"),
        "zones": {z: sum(sp["zone"] == z for sp in resolved) for z in ZONES},
        "true_before_event": sum(sp["true_before_event"] for sp in resolved),
    }


def fmt(number: float | None, band: str = "level") -> str:
    if number is None:
        return "—"
    if band == "relative":
        return f"{number:+.1%}"
    sign = "+" if band == "change" and number > 0 else ""
    return f"{sign}{number:,.0f}" if abs(number) >= 1000 else f"{sign}{number:,.4g}"


def report(results: list[dict], summary: dict) -> str:
    lines = ["# Stance playbook resolution", "", "```json", json.dumps(summary, indent=1, ensure_ascii=False), "```", ""]
    for r in results:
        lines += [f"## {r['event']} {r.get('entity') or ''} — {r['card']}", "", f"截止日 {r['as_of']}。{r['core_claim']}", ""]
        if r["abstain_reason"]:
            lines += [f"棄權：{r['abstain_reason']}", ""]
            continue
        lines += ["| 指標 | 期間 | 基準 | 區間（低於 / 高於） | 機率 低/中/高 | 實際 | 偏離 | 落點 → 支持 | RPS | 歷史參考 RPS |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for sp in r["signposts"]:
            base = (sp.get("baseline") or {}).get("value")
            actual = (sp.get("actual") or {}).get("value")
            probs = "/".join(f"{p:.2f}" for p in sp["probs"])
            result = (f"{sp['zone']} → {sp['supports']}" if sp["status"] == "resolved" else sp["status"])
            if sp.get("true_before_event"):
                result += "（事件前已成立）"
            lines.append(
                f"| {sp['metric']} | {sp['period_end']} ({sp['duration']}) | {sp['baseline_method']} {fmt(base)} "
                f"| {fmt(sp['lower'], sp['band'])} / {fmt(sp['upper'], sp['band'])} | {probs} | {fmt(actual)} "
                f"| {fmt(sp.get('deviation'), sp['band'])} | {result} | {fmt(sp.get('rps'))} | {fmt(sp.get('rps_history'))} |")
        lines.append("")
    return "\n".join(lines)


def fetch(playbooks: list[Playbook], cache: Path, user_agent: str) -> list[str]:
    from research.economic_eval_cohort import Sec
    sec, fetched = Sec(user_agent), []
    cache.mkdir(parents=True, exist_ok=True)
    for cik in sorted({pb.cik for pb in playbooks if pb.signposts}):
        path = cache_path(cache, cik)
        if not path.exists():
            try:
                path.write_bytes(sec.get(URL.format(int(cik))))
            except Exception as exc:    # an issuer with no XBRL facts answers 404; its signposts stay unresolved
                if "404" not in str(exc):
                    raise
                fetched.append(f"{cik}: no companyfacts")
                continue
            fetched.append(cik)
    return fetched


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("phase", choices=("fetch", "resolve"))
    parser.add_argument("--playbooks", type=Path, required=True)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--now", type=date.fromisoformat, default=date.today())
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    playbooks = load_playbooks(args.playbooks)
    if args.phase == "fetch":
        agent = os.getenv("SEC_USER_AGENT", "")
        if not re.search(r"\S+@\S+", agent):
            raise SystemExit("set SEC_USER_AGENT to a name and contact email")
        print(json.dumps({"fetched": fetch(playbooks, args.cache, agent)}))
        return
    results = resolve_all(playbooks, args.cache, args.now)
    summary = summarize(results)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "resolutions.json").write_text(json.dumps({"summary": summary, "results": results}, indent=1,
                                                              ensure_ascii=False))
        (args.out / "report.md").write_text(report(results, summary))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
