import json
import sys
from datetime import date, timedelta

import pytest

from research import economic_eval as ev
from research import stance_dossier as do
from research import stance_playbook as sp

ENDS = ["2023-03-31", "2023-06-30", "2023-09-30", "2023-12-31", "2024-03-31", "2024-06-30", "2024-09-30"]
STARTS = ["2023-01-01", "2023-04-01", "2023-07-01", "2023-10-01", "2024-01-01", "2024-04-01", "2024-07-01"]
AS_OF, NOW = date(2024, 8, 20), date(2024, 12, 1)     # the cutoff sits after the June quarter's filing
EVENT = {"id": "N01", "cik": "42", "target": "Test Co", "date": AS_OF.isoformat(), "url": "https://example.test/8k"}
CARD = {"mechanism": "新產線投產後出貨增加。", "condition": "產線如期量產。", "prediction": "第三季營收季增。",
        "invalidation": "第三季營收季減。", "financial_effect": "營收增加。", "baseline": "第二季營收。",
        "public_check": "下一份 10-Q。"}


def series(values, flow=True, lag=40):
    """One fact per quarter, each filed `lag` days after the quarter ends under its own accession."""
    rows = []
    for index, amount in enumerate(values):
        if amount is None:
            continue
        filed = (date.fromisoformat(ENDS[index]) + timedelta(days=lag)).isoformat()
        row = {"end": ENDS[index], "val": amount, "filed": filed, "accn": f"A-{index}", "form": "10-Q",
               "fy": int(ENDS[index][:4]), "fp": f"Q{index % 4 + 1}"}
        rows.append(row | ({"start": STARTS[index]} if flow else {}))
    return rows


def companyfacts(usd, shares=None, per_share=None, dei=None):
    gaap = {concept: {"units": {"USD": rows}} for concept, rows in usd.items()}
    gaap |= {concept: {"units": {"shares": rows}} for concept, rows in (shares or {}).items()}
    gaap |= {concept: {"units": {"USD/shares": rows}} for concept, rows in (per_share or {}).items()}
    return {"entityName": "Test Co", "facts": {"us-gaap": gaap, "dei": dei or {}}}


def profitable():
    """Ten shares, half of revenue is gross profit, and the September quarter is filed after the cutoff."""
    revenue = [100, 100, 100, 100, 110, 120, 130]
    restated = {"end": "2024-06-30", "start": "2024-04-01", "val": 999, "filed": "2024-12-15", "accn": "LATE",
                "form": "10-K"}
    return companyfacts(
        {"Revenues": series(revenue) + [restated], "GrossProfit": series([r / 2 for r in revenue]),
         "OperatingIncomeLoss": series([r / 5 for r in revenue]), "NetIncomeLoss": series([r * .16 for r in revenue]),
         "NetCashProvidedByUsedInOperatingActivities": series([30] * 7),
         "PaymentsToAcquirePropertyPlantAndEquipment": series([10] * 7),
         "InterestExpense": series([4] * 7), "Assets": series([1000] * 7, flow=False),
         "CashAndCashEquivalentsAtCarryingValue": series([200] * 7, flow=False),
         "LongTermDebt": series([300] * 7, flow=False)},
        shares={"WeightedAverageNumberOfDilutedSharesOutstanding": series([10] * 7),
                "CommonStockSharesOutstanding": series([10] * 7, flow=False)},
        per_share={"EarningsPerShareDiluted": series([r * .016 for r in revenue])},
        dei={"EntityPublicFloat": {"units": {"USD": [{"end": "2023-06-30", "val": 600, "filed": "2024-02-09",
                                                       "accn": "A-3"}]}}})


def burning():
    """No revenue, 30 a quarter out of the door, 120 in the bank and 100 shares."""
    return companyfacts(
        {"NetIncomeLoss": series([-30] * 7), "NetCashProvidedByUsedInOperatingActivities": series([-30] * 7),
         "Assets": series([150] * 7, flow=False),
         "CashAndCashEquivalentsAtCarryingValue": series([120] * 7, flow=False)},
        shares={"CommonStockSharesOutstanding": series([80, 80, 90, 90, 100, 100, 110], flow=False)})


def signpost(**over):
    base = dict(metric="revenue", period_end="2024-09-30", duration="quarter", baseline="prior_period",
                band="relative", lower=-.05, upper=.05, p_below=.2, p_within=.3, p_above=.5, stance_below="bear",
                stance_within="base", stance_above="bull", source_text="第三季營收季增")
    return base | over


def record(*signposts, **over):
    notes = [{"direction": "up", "magnitude_from_card": False, "carries_core": True}] * len(signposts)
    return {"card": "run/N01-Terra-Nr4", "event": "N01", "cik": "42", "as_of": AS_OF.isoformat(), "attempts": 1,
            "errors": [], "core_claim": "新產線讓營收季增", "status": "translated", "core_covered": True,
            "signposts": list(signposts), "notes": notes} | over


PRICE = {"price": 68.8, "at": "2024-08-19", "source": "測試報價"}


@pytest.fixture(autouse=True)
def small_numbers(monkeypatch):
    monkeypatch.setattr(do, "MIN_FLOAT", 100)   # the fixtures count in units, not millions


def test_the_profile_reads_only_what_was_public_at_the_cutoff():
    prof = do.profile(profitable(), AS_OF)
    assert prof["period_end"] == "2024-06-30" and prof["report"]["filed"] == "2024-08-09"
    assert prof["quarter"]["revenue"] == {"value": 120, "period_end": "2024-06-30", "filed": "2024-08-09",
                                          "accn": "A-5", "how": "direct"}
    assert (prof["trailing"]["revenue"]["value"], prof["trailing"]["revenue"]["how"]) == (430, "four_quarters")
    assert prof["trailing"]["eps_diluted"]["value"] == pytest.approx(6.88)
    ratios = prof["ratios"]
    assert (ratios["gross_margin"], ratios["incremental_margin"], ratios["operating_margin"]) == (.5, .5, .2)
    assert ratios["revenue_growth"] == pytest.approx(.2) and ratios["share_growth"] == 0
    assert (ratios["free_cash_flow"], ratios["net_debt"], ratios["runway_months"]) == (80, 100, None)
    assert (prof["shares"], prof["shares_at"], prof["diluted"], prof["tax_rate"]) == (10, "2024-06-30", 10, do.TAX)
    assert "short_term_debt" in prof["missing"] and "revenue" not in prof["missing"]
    assert do.profile(profitable(), date(2023, 1, 1)) is None


def test_a_loss_maker_gets_a_runway_and_an_issuer_without_quarters_falls_back_to_its_fiscal_year():
    prof = do.profile(burning(), AS_OF)
    assert (prof["ratios"]["burn_per_month"], prof["ratios"]["runway_months"], prof["tax_rate"]) == (10, 12, 0)
    spender = profitable()      # profitable, yet capital spending exceeds operating cash flow: no burn rate
    spender["facts"]["us-gaap"]["PaymentsToAcquirePropertyPlantAndEquipment"]["units"]["USD"] = series([50] * 7)
    assert do.profile(spender, AS_OF)["ratios"] | {"free_cash_flow": -80, "burn_per_month": None} \
        == do.profile(spender, AS_OF)["ratios"]
    assert prof["ratios"]["share_growth"] == pytest.approx(.25)
    assert (prof["ratios"]["debt"], prof["ratios"]["net_debt"]) == (None, None)     # no debt concept is not zero debt
    val = do.frame(prof, {"price": 5.0, "at": "2024-08-19", "source": "x"})
    assert (val["method"], val["market_cap"], val["dilution_to_fund_a_year"]) == ("cash_runway", 500, .24)
    assert val["enterprise_value"] is None
    assert do.frame(prof, None)["price"] is None
    annual = companyfacts({"Revenues": [{"start": "2023-07-01", "end": "2024-06-30", "val": 400, "filed": "2024-08-09",
                                         "accn": "K", "form": "10-K", "fy": 2024, "fp": "FY"}],
                           "Assets": series([1000] * 7, flow=False)})
    assert do.profile(annual, AS_OF)["trailing"]["revenue"] | {"value": 400, "how": "fiscal_year"} \
        == do.profile(annual, AS_OF)["trailing"]["revenue"]


def test_zones_become_reported_numbers_with_history_filing_date_and_settlement():
    facts, prof = profitable(), do.profile(profitable(), AS_OF)
    row = do.signpost_row(facts, sp.Signpost.model_validate(signpost()), {}, AS_OF, NOW, prof, do.frame(prof, PRICE))
    assert (row["baseline"]["value"], row["baseline_status"]) == (120, "reported")
    assert row["thresholds"] == {"lower": pytest.approx(114), "upper": pytest.approx(126)}
    assert [row["zones"][z]["history"] for z in sp.ZONES] == [0, 3, 2] and row["history_periods"] == 5
    assert row["expected_filing"] == "2024-11-09"
    assert row["resolution"] | {"status": "resolved", "zone": "above", "supports": "bull", "actual": 130,
                                "filed": "2024-11-09"} == row["resolution"]
    later = do.signpost_row(facts, sp.Signpost.model_validate(signpost(period_end="2024-12-31")), {}, AS_OF, NOW,
                            prof, do.frame(prof, None))
    assert (later["baseline"]["value"], later["baseline_status"]) == (120, "provisional")
    assert later["resolution"]["status"] == "pending"
    early = date(2024, 7, 20)       # before the June quarter is filed, so the March quarter stands in as the baseline
    first = do.signpost_row(facts, sp.Signpost.model_validate(signpost()), {}, early, NOW, do.profile(facts, early),
                            do.frame(do.profile(facts, early), None))
    assert (first["baseline"]["value"], first["baseline_status"]) == (110, "provisional")
    assert first["thresholds"]["upper"] == pytest.approx(115.5)
    assert first["resolution"]["baseline"] == 120 and first["resolution"]["thresholds"]["upper"] == pytest.approx(126)


def test_the_valuation_reading_follows_the_channel_of_the_metric():
    facts, prof = profitable(), do.profile(profitable(), AS_OF)
    val = do.frame(prof, PRICE)
    assert (val["method"], val["pe"], val["market_cap"], val["enterprise_value"]) == ("pe", pytest.approx(10), 688, 788)
    assert val["price_suspect"] is False
    up = do.signpost_row(facts, sp.Signpost.model_validate(signpost()), {}, AS_OF, NOW, prof, val)["valuation"]
    assert up["channel"] == "revenue"       # 6 more revenue, half reaches pre-tax income, 21% tax, ten shares
    assert up["upper"]["eps"] == pytest.approx(.237) and up["upper"]["eps_per_year"] == pytest.approx(.948)
    assert up["upper"]["share_of_trailing_eps"] == pytest.approx(.948 / 6.88)
    assert up["upper"]["per_share_at_pe"] == pytest.approx(9.48)
    assert up["lower"]["eps"] == pytest.approx(-.237)
    cost = do.signpost_row(facts, sp.Signpost.model_validate(signpost(metric="interest_expense")), {}, AS_OF, NOW,
                           prof, val)["valuation"]
    assert cost["channel"] == "pretax" and cost["upper"]["eps"] == pytest.approx(-.2 * .79 / 10)
    assert (up["against_stance"], cost["against_stance"]) == ([], ["lower", "upper"])   # dearer interest called bullish
    year = sp.Signpost.model_validate(signpost(period_end="2024-12-31", duration="year", baseline="year_ago"))
    annual = profitable()
    annual["facts"]["us-gaap"]["Revenues"]["units"]["USD"].append(
        {"start": "2023-01-01", "end": "2023-12-31", "val": 400, "filed": "2024-02-09", "accn": "A-3", "form": "10-K"})
    whole = do.signpost_row(annual, year, {}, AS_OF, NOW, prof, val)["valuation"]["upper"]
    assert whole["eps"] == pytest.approx(20 * .5 * .79 / 10) and "eps_per_year" not in whole
    bank = companyfacts({"NetIncomeLoss": series([50] * 7), "InterestIncomeExpenseNet": series([90] * 7),
                         "Assets": series([9000] * 7, flow=False)})
    owned = do.profile(bank, AS_OF)
    margin = sp.Signpost.model_validate(signpost(metric="net_interest_income"))
    read = do.signpost_row(bank, margin, {}, AS_OF, NOW, owned, do.frame(owned, None))["valuation"]["upper"]
    assert do.frame(owned, None)["method"] == "earnings"    # income without a per-share figure
    assert read == {"net_income": pytest.approx(4.5 * .79), "share_of_trailing_net_income": pytest.approx(4.5 * .79 * 4 / 200)}
    debt = sp.Signpost.model_validate(signpost(metric="long_term_debt", duration="instant"))
    assert do.signpost_row(facts, debt, {}, AS_OF, NOW, prof, val)["valuation"]["upper"] == {
        "debt": pytest.approx(15), "per_share": pytest.approx(1.5), "share_of_market_cap": pytest.approx(15 / 688)}
    size = sp.Signpost.model_validate(signpost(metric="total_assets", duration="instant"))
    assert do.signpost_row(facts, size, {}, AS_OF, NOW, prof, val)["valuation"] == {"channel": None}
    mixed = sp.Signpost.model_validate(signpost(metric="revenue - interest_expense"))
    assert do.signpost_row(facts, mixed, {}, AS_OF, NOW, prof, val)["valuation"] == {"channel": None}
    assert do.single("rd_expense + sga_expense", do.CHANNELS) == ("pretax", -1)
    assert do.single("operating_cash_flow - capex", do.CHANNELS) == ("cash", 1)


def test_new_shares_read_as_dilution_proceeds_and_runway():
    facts, prof = burning(), do.profile(burning(), AS_OF)
    shares = sp.Signpost.model_validate(signpost(metric="shares_outstanding", duration="instant", lower=-.02, upper=.02))
    reading = do.signpost_row(facts, shares, {}, AS_OF, NOW, prof, do.frame(prof, {"price": 5.0, "at": "2024-08-19",
                                                                                 "source": "x"}))["valuation"]
    assert reading["upper"] == {"dilution": pytest.approx(.02), "eps_at_same_income": pytest.approx(-.02 / 1.02),
                                "proceeds_at_price": pytest.approx(10), "runway_months": pytest.approx(1)}
    unpriced = do.signpost_row(facts, shares, {}, AS_OF, NOW, prof, do.frame(prof, None))["valuation"]
    assert set(unpriced["upper"]) == {"dilution", "eps_at_same_income"}


def test_links_for_the_app_carry_the_threshold_and_the_app_computes_the_same_effect():
    facts, prof = profitable(), do.profile(profitable(), AS_OF)
    drafts = [signpost(), signpost(metric="interest_expense"), signpost(period_end="2024-12-31", duration="year",
                                                                        baseline="year_ago")]
    signposts = [sp.Signpost.model_validate(d) for d in drafts]
    rows = [do.signpost_row(facts, s, {}, AS_OF, NOW, prof, do.frame(prof, None)) for s in signposts]
    links = do.driver_links(EVENT, "新產線讓營收季增", CARD, signposts, rows, prof)
    assert [(row["signpost"], row["stance"]) for row in links] == [(0, "bull"), (0, "bear")]    # only the quarter of revenue
    bull = links[0]
    assert bull["link"]["impacts"] == [{"period_end": "2024-09-30", "metric": "segment_revenue",
                                        "segment": "consolidated", "delta": "6.00"}]
    assert (bull["link"]["origin"], bull["link"]["falsifier"]) == ("model_draft", CARD["invalidation"])
    assert bull["quarter"]["evidence_ids"] == ["sec:A-5"] and float(bull["quarter"]["opex"]) == 36
    assert float(bull["effect"]["eps"]) == pytest.approx(rows[0]["valuation"]["upper"]["eps"])
    assert float(bull["effect"]["net_income"]) == pytest.approx(2.37)
    assert float(links[1]["effect"]["eps"]) == pytest.approx(-.237)
    merged = sp.Signpost.model_validate(signpost(stance_within="bull"))     # a stance that holds at the baseline
    held = do.signpost_row(facts, merged, {}, AS_OF, NOW, prof, do.frame(prof, None))
    assert [row["stance"] for row in do.driver_links(EVENT, "x", CARD, [merged], [held], prof)] == ["bear"]
    costs = sp.Signpost.model_validate(signpost(metric="operating_income", lower=-.9, upper=3))
    refused = do.driver_links(EVENT, "x", CARD, [costs], [do.signpost_row(facts, costs, {}, AS_OF, NOW, prof,
                                                                         do.frame(prof, None))], prof)
    assert "refused" in refused[0] and refused[0]["stance"] == "bull"   # expenses cannot fall below zero


def test_stances_merge_adjacent_zones_into_one_range():
    facts, prof = profitable(), do.profile(profitable(), AS_OF)
    held = sp.Signpost.model_validate(signpost(stance_within="bull", p_below=.2, p_within=.4, p_above=.4))
    row = do.signpost_row(facts, held, {}, AS_OF, NOW, prof, do.frame(prof, None))
    found = do.stances([row])
    assert found["bull"] == [{"signpost": 0, "zones": ["within", "above"], "from": pytest.approx(114), "to": None,
                              "probability": pytest.approx(.8), "history": 5}]
    assert found["bear"][0] | {"from": None, "to": pytest.approx(114)} == found["bear"][0] and found["base"] == []
    assert do.zone_range(row, ["within", "above"]) == "不低於 114.00美元"
    assert do.zone_range(row, ["below", "above"]) == "低於 114.00美元 或高於 126.00美元"
    assert do.zone_range(row, ["above"]) == "高於 126.00美元" and do.zone_range(row, list(sp.ZONES)) == "任何結果"


def test_a_dossier_keeps_every_part_and_says_what_is_missing():
    full = do.build("run/N01-Terra-Nr4", CARD, EVENT, record(signpost()), profitable(), NOW, PRICE)
    assert full["playbook"]["status"] == "translated" and len(full["earnings_links"]) == 2
    assert not any("股價" in gap for gap in full["gaps"]) and any("PEValuation" in gap for gap in full["gaps"])
    text = do.render(full)
    for part in ("## 一、假說", "## 二、劇本", "## 三、財報研究", "## 四、估值銜接", "## 五、尚缺", "高於 126.00美元",
                 "支持多方", "本益比 10.0 倍", "營收 +6.00美元", "過去 5 期中 2 期"):
        assert part in text
    abstained = record(status="abstained", abstain_category="non_financial_event", abstain_reason="董事異動")
    del abstained["signposts"], abstained["notes"]
    bare = do.build("run/N01-Terra-Nr4", CARD, EVENT, abstained, profitable(), NOW)
    assert bare["playbook"]["signposts"] == [] and bare["financials"]["quarter"]["revenue"]["value"] == 120
    assert "董事異動" in bare["gaps"][0] and any("未提供股價" in gap for gap in bare["gaps"])
    assert "沒有可自動結算的路標" in do.render(bare)
    empty = do.build("run/N01-Terra-Nr4", CARD, EVENT, None, {}, NOW)
    assert (empty["playbook"]["status"], empty["financials"], empty["valuation"]) == ("not_decomposed", None, None)
    assert "沒有財報數字" in do.render(empty)
    with pytest.raises(ValueError, match="after the cutoff"):
        do.build("run/N01-Terra-Nr4", CARD, EVENT, None, profitable(), NOW, PRICE | {"at": "2024-08-21"})
    split = do.build("run/N01-Terra-Nr4", CARD, EVENT, None, profitable(), NOW, PRICE | {"price": 6880.0})
    assert split["valuation"]["price_suspect"] and any("分割" in gap for gap in split["gaps"])
    dated = profitable()        # a cover page older than the balance sheet
    dated["facts"]["dei"]["EntityCommonStockSharesOutstanding"] = {"units": {"shares": [
        {"end": "2023-11-08", "val": 8, "filed": "2023-11-13", "accn": "A-2"}]}}
    assert do.build("run/N01-Terra-Nr4", CARD, EVENT, None, dated, NOW, PRICE)["financials"]["shares"] == 10
    dated["facts"]["us-gaap"].pop("CommonStockSharesOutstanding")
    old = do.build("run/N01-Terra-Nr4", CARD, EVENT, None, dated, NOW, PRICE)
    assert old["financials"]["shares"] == 8 and any("市值會被低估" in gap for gap in old["gaps"])
    mistagged = do.profile(profitable(), AS_OF)     # a float entered as 33 dollars cannot make a price suspect
    mistagged["balance"]["public_float"]["value"] = 33.0
    assert do.frame(mistagged, PRICE | {"price": 6880.0}) | {"price_suspect": False, "cap_to_public_float": None} \
        == do.frame(mistagged, PRICE | {"price": 6880.0})
    stale = do.build("run/N01-Terra-Nr4", CARD, EVENT | {"date": "2025-06-01"}, None, profitable(), date(2025, 7, 1))
    assert any("可能缺少較新的申報" in gap for gap in stale["gaps"]) and not any("較新" in gap for gap in full["gaps"])
    costs = do.build("run/N01-Terra-Nr4", CARD, EVENT, record(signpost(metric="interest_expense")), profitable(), NOW)
    assert "換算的方向與卡片的立場相反" in do.render(costs)
    early = do.build("run/N01-Terra-Nr4", CARD, EVENT | {"date": "2024-07-20"}, record(signpost()), profitable(), NOW)
    assert "基準期實際申報 120.00美元，門檻改為 114.00美元 與 126.00美元" in do.render(early)
    assert "基準期實際申報" not in text


def test_the_command_line_decomposes_new_cards_and_builds_dossiers(tmp_path, monkeypatch, capsys):
    cards = tmp_path / ev.OUTPUT / "run" / "cards"
    cards.mkdir(parents=True)
    for name in ("N01-Terra-Nr4", "N01-Astra-Nr4", "N01-Terra-N"):
        (cards / f"{name}.json").write_text(json.dumps({"card": CARD}, ensure_ascii=False))
    cache = tmp_path / sp.CACHE
    cache.mkdir(parents=True)
    sp.cache_path(cache, "42").write_text(json.dumps(profitable()))
    (tmp_path / "prices.json").write_text(json.dumps({"N01": PRICE}))
    reply = {"core_claim": "新產線讓營收季增", "abstain_category": None, "abstain_reason": None, "signposts": [
        {"metric": "revenue", "period_end": "2024-09-30", "duration": "quarter", "baseline": "prior_period",
         "band": "relative", "direction": "up", "lower": None, "upper": None, "magnitude_from_card": False,
         "stance_below": "bear", "stance_within": "base", "stance_above": "bull", "carries_core": True,
         "source_text": "第三季營收季增"}]}
    calls = []
    monkeypatch.setattr(ev, "load_events", lambda root, study: ([EVENT], "seal"))
    monkeypatch.setattr(ev, "route", lambda model, prompt, schema: (
        calls.append(model) or reply, {"seconds": 1.0, "cost_usd": .02, "usage": {}}))
    common = ["stance_dossier", "--study", "dev72", "--run", "run", "--arm", "Nr4", "--root", str(tmp_path)]
    monkeypatch.setattr(sys, "argv", [*common[:1], "decompose", *common[1:], "--backbones", "Terra"])
    do.main()
    assert calls == ["claude-sonnet-5-5"]       # one card, the fixed decomposer, the other backbone left alone
    assert json.loads(capsys.readouterr().out)["status"] == {"translated": 1}
    monkeypatch.setattr(sys, "argv", [*common[:1], "build", *common[1:], "--now", "2024-12-01", "--prices",
                                      str(tmp_path / "prices.json")])
    do.main()
    summary = json.loads(capsys.readouterr().out)
    assert summary | {"cards": 2, "with_financials": 2, "with_playbook": 1, "signposts": 1, "with_price": 2,
                      "resolution": {"resolved": 1}, "with_earnings_links": 1,
                      "playbook_status": {"not_decomposed": 1, "translated": 1}} == summary
    out = tmp_path / do.OUTPUT / "run-Nr4"
    assert json.loads((out / "summary.json").read_text()) == summary
    assert "支持多方" in (out / "dossiers" / "run--N01-Terra-Nr4.md").read_text()
    assert json.loads((out / "dossiers" / "run--N01-Astra-Nr4.json").read_text())["playbook"]["signposts"] == []
