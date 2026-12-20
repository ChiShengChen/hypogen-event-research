"""Generate the pre-outcome register. Prints to stdout and never opens an outcome file."""

import json
from datetime import date
from hashlib import sha256
from pathlib import Path

from research.hypogen2.tw_earnings import replay
from research.hypogen2.tw_earnings.followup import NineMonths
from research_app import driver_search as ds
from research_app import tw_earnings as tw

ROOT = Path(__file__).resolve().parent
AS_OF = "2026-12-20"
PERIOD_END = "2026-12-31"


def source():
    return json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))


def month(label):
    y, m = map(int, label.split("-"))
    if not 1 <= m <= 12:
        raise ValueError("無效月份")
    return y * 12 + m - 1


def input_hashes():
    paths = (
        ROOT / "sources.json",
        ROOT / "PROTOCOL.md",
        replay.ROOT / "monthly.json",
        replay.ROOT / "2026.json",
    )
    return {
        str(p.relative_to(ROOT.parent)): sha256(p.read_bytes()).hexdigest()
        for p in paths
    }


def prepare(t):
    rows = ds.parse(t["table"], t["basis"])
    n = len(next(iter(rows.values())))
    ahead = month(t["target"]) - month(t["first"]) - n + 1
    if ahead not in (1, 2) or t["target"] != AS_OF[:7]:
        raise ValueError("歷史期間與截止月不符")
    for link in t["sources"]:
        tw.check_link(link)
    return rows, ahead


def monthly(t):
    rows, ahead = prepare(t)
    for i, target in enumerate(t["targets"], 1):
        report = ds.predict(rows, target, t["basis"], ahead)
        if report["forecast_pct"] is None:
            raise ValueError("找不到可事前驗證的分解")
        unit = "TWD_m" if t["basis"] == "level" else "YoY_pct"
        yield {
            "id": t["id"] + str(i),
            "issuer": t["issuer"],
            "scope": t["scope"],
            "period": t["target"],
            "deadline": "2027-02-28",
            "metric": target,
            "unit": unit,
            "value": report["forecast_level"]
            if unit == "TWD_m"
            else report["forecast_pct"],
            "growth_pct": report["forecast_pct"],
            "comparison": "yoy",
            "base": report["base"],
            "baselines_pct": {
                "last": report["last_pct"],
                "direct": report["direct_pct"],
            },
            "expected": report["test"]["scenarios"][0]["directions"],
            "factor_pct": report["factor_pct"],
            "sources": t["sources"],
            "last_input": tw.ym(month(t["target"]) - ahead),
            "ahead": ahead,
            "relationships": report["fits"],
            "test": report["test"],
        }


def quarterly(data):
    companies, years = replay.archive()
    for r in replay.read("2026.json"):
        years[r["code"], 2026] = NineMonths.model_validate(r)
    for r in data["semis"]:
        code = r["code"]
        y = years[code, 2026]
        if (
            r["scale"] != y.scale
            or r["issuer"] != companies[code].issuer
            or r["source"] != y.source
            or len(r["oct_nov"]) != 2
        ):
            raise ValueError("公司、期間、金額單位或來源有異。")
        brief = replay.prepare(years, code, "2026Q4")
        if brief.cutoff != date.fromisoformat(data["as_of"]):
            raise ValueError("預測截止日不符")
        obs = [
            tw.Observation(
                month=m,
                sales_m=x * y.scale / 1e6,
                source=y.source,
                available=brief.cutoff,
            )
            for m, x in zip(brief.query_dates, r["oct_nov"], strict=True)
        ]
        result = tw.forecast(tw.Request(brief=brief, observations=obs))
        base = result["previous_m"]
        amount = result["lead"]["total_m"]
        case = {
            "id": code,
            "issuer": r["issuer"],
            "scope": "IFRS 合併單季",
            "period": brief.target,
            "deadline": "2027-04-30",
            "metric": "revenue",
            "unit": "TWD_m",
            "value": amount,
            "growth_pct": ds.growth(amount / base),
            "comparison": "qoq",
            "base": base,
            "baselines_m": {
                "flat": base,
                "run_rate": round(1.5 * sum(o.sales_m for o in obs), 6),
            },
            "sources": [y.source],
            "months_m": result["lead"]["months_m"],
            "reference": result["lead"]["reference"],
            "last_input": obs[-1].month,
            "expected": {},
        }
        if code == "2408":
            article = data["releases"][-1]
            if article["period"] != "2026Q3":
                raise ValueError("事件期別不符")
            idea = ds.interpret(
                ds.Excerpt(text=article["text"], total_pct=case["growth_pct"])
            )
            case.update(
                expected=idea["test"]["scenarios"][0]["directions"],
                facts=idea["facts"],
                test=idea["test"],
            )
            case["sources"].append(article["source"])
        yield case


def build():
    data = source()
    if data["as_of"] != AS_OF:
        raise ValueError("歷史截止日不可改寫")
    cases = [c for t in data["tables"] for c in monthly(t)] + list(quarterly(data))
    if len(cases) != 8 or {c["id"] for c in cases} != {
        "uniqlo1",
        "mcd1",
        "eva1",
        "eva2",
        "2330",
        "2303",
        "2408",
        "2454",
    }:
        raise ValueError("觀測集不完整")
    return {
        "version": 1,
        "as_of": AS_OF,
        "period_end": PERIOD_END,
        "inputs": input_hashes(),
        "status_at_freeze": "pending",
        "cases": cases,
    }


if __name__ == "__main__":
    print(replay.encode(build()), end="")
