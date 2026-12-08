"""Offline tests for the paper-trading backtest: no model calls, no network."""
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from research import economic_eval as ev
from research import trade_backtest as tb

ROW = {"id": "HO01", "target": "Acme Corp", "date": "2026-10-01", "group": "agreements",
       "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm", "source_submission": "https://x/edgar/data/1/0001.txt",
       "evidence": "Item 1.01 Entry into a Material Definitive Agreement. Acme signed a supply agreement. " * 8}
PLAN = {"direction": "long", "conviction": 2, "holding_days": 3, "stop_loss_pct": 5.0, "take_profit_pct": 0.0,
        "thesis_link": "t", "exit_trigger": "e", "p_outperform": .6}


def weekdays(start: date, count: int) -> list[date]:
    days, day = [], start
    while len(days) < count:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)
    return days


def chart(days, opens, closes, adjusted=None, offset=-14400):
    stamps = [int(datetime(d.year, d.month, d.day, 13, 30, tzinfo=timezone.utc).timestamp()) for d in days]
    return {"chart": {"result": [{"meta": {"gmtoffset": offset}, "timestamp": stamps,
                                  "indicators": {"quote": [{"open": opens, "close": closes}],
                                                 "adjclose": [{"adjclose": adjusted or closes}]}}], "error": None}}


def test_cover_page_symbol_and_ticker_file(tmp_path):
    page = (b'<td><ix:nonNumeric contextRef="c" name="dei:Security12bTitle">Common</ix:nonNumeric></td>'
            b'<td><ix:nonNumeric contextRef="c" name="dei:TradingSymbol" id="f1"><span>BRK.B</span></ix:nonNumeric>'
            b'<ix:nonNumeric name="dei:TradingSymbol">ACMEW</ix:nonNumeric>')
    assert tb.cover_symbol(page) == "BRK.B"
    assert tb.cover_symbol(b'<ix:nonNumeric name="dei:TradingSymbol">N/A</ix:nonNumeric>') is None
    (tmp_path / "0001.txt").write_bytes(page)
    found = tb.build_tickers([ROW, {**ROW, "id": "HO02", "source_submission": "https://x/9.txt"}], tmp_path)
    assert found["HO01"] == {"ticker": "BRK.B", "source": "cover_page", "note": "Acme Corp"}
    assert found["HO02"]["ticker"] is None and found["HO02"]["note"] == "submission not cached"


def test_bars_adjust_opens_and_keep_the_exchange_date():
    days = weekdays(date(2026, 10, 1), 3)
    record = chart(days, [10.0, None, 12.0], [10.0, 11.0, 12.0], [5.0, 5.5, 6.0])
    found = tb.bars(record)
    assert [(b.day, b.open, b.close) for b in found] == [(days[0], 5.0, 5.0), (days[2], 6.0, 6.0)]
    assert tb.bars({"chart": {"error": {"code": "Not Found"}, "result": None}}) == []


def test_entry_is_the_first_open_after_the_filing_day_and_returns_are_market_adjusted():
    days = weekdays(date(2026, 10, 1), 6)  # Oct 1 is the filing day; its bar must not be used
    stock = tb.bars(chart(days, [99, 100, 101, 102, 103, 104], [99.5, 101, 102, 110, 104, 105]))
    market = {b.day: b for b in tb.bars(chart(days, [50, 50, 50, 50, 50, 50], [50, 50.5, 51, 51, 52, 52]))}
    status, moves = tb.outcome(stock, market, date(2026, 10, 1), (1, 3, 9))
    assert status == "ok" and set(moves) == {1, 3}
    assert moves[1] == pytest.approx((101 / 100 - 1, 50.5 / 50 - 1))
    assert moves[3] == pytest.approx((110 / 100 - 1, 51 / 50 - 1))
    assert tb.outcome(stock, market, days[-1], (1,))[0] == "no_price"


def test_the_plan_rule_exits_at_stop_target_or_holding_day():
    days = weekdays(date(2026, 10, 1), 6)
    stock = tb.bars(chart(days, [100] * 6, [100, 98, 94, 97, 120, 120]))
    market = {b.day: b for b in tb.bars(chart(days, [50] * 6, [50] * 6))}
    stopped = tb.by_plan(stock, market, date(2026, 9, 30), PLAN)
    assert (stopped["days"], stopped["reason"]) == (3, "stop") and stopped["raw"] == pytest.approx(-.06 - .002)
    short = tb.by_plan(stock, market, date(2026, 9, 30), PLAN | {"direction": "short", "take_profit_pct": 5.0})
    assert (short["days"], short["reason"]) == (3, "target") and short["adjusted"] == pytest.approx(.06 - .002)
    held = tb.by_plan(stock, market, date(2026, 9, 30), PLAN | {"stop_loss_pct": 0.0})
    assert (held["days"], held["reason"]) == (3, "holding")
    assert tb.by_plan(stock, market, date(2026, 10, 6), PLAN) is None  # not realised yet


def test_plans_outside_the_preregistered_ranges_fail():
    assert tb.check(PLAN)["conviction"] == 2
    assert tb.check(PLAN | {"direction": "no_trade", "conviction": 3, "holding_days": 0})["conviction"] == 0
    for bad in ({"conviction": 4}, {"holding_days": 0}, {"holding_days": 121}, {"stop_loss_pct": 150},
                {"direction": "hold"}, {"p_outperform": 1.2}, {"direction": "no_trade", "p_outperform": -.1}):
        with pytest.raises(ValueError):
            tb.check(PLAN | bad)


class Transport:
    def __init__(self, answers):
        self.answers, self.prompts = list(answers), []

    def __call__(self, model, prompt, schema):
        self.prompts.append((model, prompt))
        return self.answers.pop(0), {"seconds": 0.1, "usage": {}, "cost_usd": 0.02}


def test_plan_arms_read_cards_and_a_missing_card_means_no_trade(tmp_path):
    cards = tmp_path / "cards"
    card = {field: f"{field} 整合" for field in ev.FIELDS}
    for arm, value in (("A1x", card), ("Nx", None)):
        folder = cards / tb.CARDS["holdout"][arm] / "cards"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"HO01-Sonnet-{arm}.json").write_text(json.dumps({"card": value}))
    transport = Transport([PLAN | {"holding_days": 500}, PLAN, PLAN | {"direction": "no_trade"}])
    store = tb.open_store(tmp_path / "out", transport=transport)
    for arm in ("A1x", "Nx", "N", "P0"):
        tb.plan_one(store, ROW, "Sonnet", arm, cards, "holdout")
    a1x = store.read("plans/HO01-Sonnet-A1x.json")
    assert a1x["status"] == "planned" and a1x["attempts"] == 2 and "holding_days 500" in a1x["errors"][0]
    assert store.read("plans/HO01-Sonnet-Nx.json")["status"] == "no_card"
    assert store.read("plans/HO01-Sonnet-N.json") is None  # N's card job unfinished: pending
    assert store.read("plans/HO01-Sonnet-P0.json")["plan"]["direction"] == "no_trade"
    prompts = [json.loads(p[len(tb.PLAN_PROMPT + ev.SUFFIX):]) for _, p in transport.prompts]
    assert prompts[0]["hypothesis"]["mechanism"] == "mechanism 整合" and prompts[-1]["hypothesis"] is None
    assert transport.prompts[0][0] == "claude-sonnet-5-5"
    assert len(tb.jobs_for(store, cards, "holdout", [ROW], ["Sonnet"], "N")) == 0


def test_report_pairs_arms_by_event_and_excludes_untradeable_issuers(tmp_path):
    days = weekdays(date(2026, 10, 1), 25)
    prices = tmp_path / "prices"
    prices.mkdir()
    rising = [100 + i for i in range(25)]
    (prices / "SPY.json").write_text(json.dumps(chart(days, [50.0] * 25, [50 + .1 * i for i in range(25)])))
    (prices / "ACME.json").write_text(json.dumps(chart(days, rising, rising)))
    (prices / "BETA.json").write_text(json.dumps(chart(days, rising[::-1], rising[::-1])))
    events = [ROW, {**ROW, "id": "HO02", "target": "Beta"}, {**ROW, "id": "HO03", "target": "FHLB"}]
    tickers = {"HO01": {"ticker": "ACME"}, "HO02": {"ticker": "BETA"}, "HO03": {"ticker": None}}
    store = tb.open_store(tmp_path / "holdout")
    for event in ("HO01", "HO02", "HO03"):
        store.write(f"plans/{event}-Opus-P0.json", {"plan": PLAN | {"direction": "no_trade", "p_outperform": .5},
                                                    "status": "planned"})
    store.write("plans/HO01-Opus-A1x.json", {"plan": PLAN | {"holding_days": 20, "stop_loss_pct": 0.0,
                                                             "p_outperform": .8}, "status": "planned"})
    store.write("plans/HO02-Opus-A1x.json", {"plan": PLAN | {"direction": "short", "holding_days": 20,
                                                             "stop_loss_pct": 0.0, "p_outperform": .2},
                                             "status": "planned"})
    summary = tb.report("holdout", events, store, prices, tickers, ["Opus"], ["P0", "A1x"])
    # Entry at the Oct 2 open (101, and 123 for the falling one); trading day 20 closes on the 21st bar,
    # where SPY has gained 52 / 50 - 1. A short gains when the stock lags the market.
    long_ = (120 / 101 - 1) - .04 - .002
    short = -((104 / 123 - 1) - .04) - .002
    arm = next(r for r in summary["arms"] if r["arm"] == "A1x" and r["measure"] == "adj_20")
    assert (arm["events"], arm["trades"], arm["hit_rate"]) == (2, 2, 1.0)
    assert arm["mean"] == pytest.approx((long_ + short) / 2)
    trade = next(r for r in summary["comparisons"] if r["comparison"] == "A1x - P0" and r["measure"] == "adj_20")
    assert trade["mean"] == pytest.approx((long_ + short) / 2) and trade["verdict"] == "above"
    # Forecasts: ACME beat SPY (p .8) and BETA lagged it (p .2), so A1x scores .25 - .2² on both; P0 says .5.
    skill = next(r for r in summary["comparisons"] if r["comparison"] == "A1x - P0" and r["measure"] == "skill_20")
    assert skill["mean"] == pytest.approx(.21) and skill["verdict"] == "above"
    weighted = next(r for r in summary["arms"] if r["arm"] == "A1x" and r["measure"] == "weighted_20")
    assert weighted["mean"] == pytest.approx((.6 * (120 / 101 - 1.04) - .6 * (104 / 123 - 1.04) - 2 * .0012) / 2)
    decision = summary["decision"]
    assert decision["outcome"] == "hypothesis_improves_forecast"
    assert decision["secondary_trade"]["outcome"] == "hypothesis_improves_trade"
    assert decision["forecast_information"] == {"P0": "inconclusive", "A1x": "above"}
    assert [(f["arm"], f["share_not_half"]) for f in summary["forecasts"]] == [("P0", 0.0), ("A1x", 1.0)]
    assert summary["excluded"] == {"untradeable": ["HO03"]} and summary["plans"]["pending"] == 0
    assert next(r for r in summary["arms"] if r["arm"] == "A1x" and r["measure"] == "adj_60")["events"] == 0
    rows = (store.root / "report" / "trades.csv").read_text().splitlines()
    assert len(rows) == 1 + 3 * 2


def test_seal_spend_and_the_budget_guard(tmp_path):
    root, output, cards = tmp_path / "repo", tmp_path / "out", tmp_path / "cards"
    for path in tb.SEALED_CODE:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(path)
    tb.tickers_path(root, "dev72").write_text("{}")
    (cards / "dev72").mkdir(parents=True)
    (cards / "dev72" / "run-seal.json").write_text("{}")
    tb.seal(root, output / "dev72", cards, "dev72", "source")
    tb.seal(root, output / "dev72", cards, "dev72", "source")
    tb.tickers_path(root, "dev72").write_text('{"N01": {"ticker": "X"}}')
    with pytest.raises(ValueError, match="tickers_sha256"):
        tb.seal(root, output / "dev72", cards, "dev72", "source")

    for folder, cost in (("dev72", 12.5), ("dev72-v2", 6.0)):  # v1 and v2 share the study's cap
        ev.Store(output / folder).write("calls/N01-Opus-P0-plan-0.json", {
            "model": "claude-opus-5-5", "result": {}, "receipt": {"usage": {}, "cost_usd": cost}})
    assert tb.spent(output) == {"by_study": {"dev72": 18.5, "holdout": 0}, "total": 18.5, "budget": 60.0}
    assert tb.unit_costs(cards, output)["Opus"] == pytest.approx(9.25)
    assert tb.guard(output, "dev72", 1.0) is None
    assert "dev72" in tb.guard(output, "dev72", 2.0)
    assert tb.guard(output, "holdout", 41.0) is None and "total" in tb.guard(output, "holdout", 42.0)
