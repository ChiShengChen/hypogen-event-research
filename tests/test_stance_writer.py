import json
import sys
from datetime import date

import pytest

from research import economic_eval as ev
from research import stance_decompose as sd
from research import stance_dossier as do
from research import stance_playbook as sp
from research import stance_writer as sw
from tests.test_stance_dossier import AS_OF, EVENT, NOW, companyfacts, series

CARD = {"mechanism": "公司會動用 ATM 額度補充資金。", "condition": "公司下達發行通知。",
        "prediction": "第三季將揭露透過此 ATM 計畫出售普通股並取得籌資所得。", "invalidation": "此 ATM 計畫未出售任何股票。",
        "financial_effect": "流通股數增加。", "baseline": "銷售上限 1.5 億美元。", "public_check": "下一份 10-Q。"}
REPORTS = [{"form": "10-Q", "filed": "2024-08-09", "fiscal": "FY2024 Q2", "period_end": "2024-06-30"}]


def issuer():
    """A loss-maker that sells stock every quarter and files no revenue."""
    return companyfacts(
        {"NetIncomeLoss": series([-30] * 7), "NetCashProvidedByUsedInOperatingActivities": series([-30] * 7),
         "ProceedsFromIssuanceOfCommonStock": series([0, 0, 0, 0, 20, 20, 60]), "Assets": series([150] * 7, flow=False),
         "CashAndCashEquivalentsAtCarryingValue": series([120] * 7, flow=False)},
        shares={"CommonStockSharesOutstanding": series([80, 80, 90, 90, 100, 100, 110], flow=False)})


def draft(**over):
    base = dict(metric="stock_issuance_proceeds", period_end="2024-09-30", duration="quarter", baseline="prior_period",
                band="relative", direction="up", lower=None, upper=None, magnitude_from_card=False,
                stance_below="base", stance_within="base", stance_above="bull", carries_core=True,
                source_text="透過此 ATM 計畫出售普通股並取得籌資所得", origin="proxy",
                confound="發行普通股所得也包含員工認股與其他增資，不只這份 ATM。")
    return base | over


def answer(*signposts, **over):
    return {"core_claim": "公司會動用 ATM", "abstain_category": None, "abstain_reason": None,
            "signposts": list(signposts)} | over


def store(tmp_path, replies):
    prompts = []

    def transport(model, prompt, schema):
        prompts.append(prompt)
        return replies[len(prompts) - 1], {"seconds": 1.0, "cost_usd": .03, "usage": {}}

    return ev.Store(tmp_path / "out", transport=transport), prompts


def test_the_wider_list_exists_only_inside_the_block():
    before = dict(sp.METRICS)
    assert not set(sw.EXTRA) & set(before)
    with sw.vocabulary():
        assert sp.METRICS["stock_issuance_proceeds"][0] == "duration"
        with sw.vocabulary():       # a nested block does not take the list away from the outer one
            pass
        assert "debt_repayments" in sp.METRICS
        sp.Signpost.model_validate({k: v for k, v in draft().items() if k in sp.Signpost.model_fields} | {
            "lower": -.05, "upper": .05, "p_below": .2, "p_within": .3, "p_above": .5})
    assert sp.METRICS == before
    assert "stock_issuance_proceeds" not in sd.prompt(CARD, EVENT, REPORTS)     # the decomposer's prompt is untouched
    for name, (kind, unit, concepts) in sw.EXTRA.items():   # every added metric can be labelled and read
        assert kind in ("duration", "instant") and unit == "USD" and concepts and name in do.LABELS


def test_what_the_issuer_files_is_the_list_the_writer_may_use():
    with sw.vocabulary():
        found = do.filed(issuer(), AS_OF)
    assert found["stock_issuance_proceeds"] == {"value": 20, "period_end": "2024-06-30", "duration": "quarter"}
    assert found["cash"]["duration"] == "instant" and "revenue" not in found and "debt_repayments" not in found
    assert "stock_issuance_proceeds" not in do.filed(issuer(), AS_OF)   # outside the block: the decomposer's list
    assert do.filed(issuer(), date(2023, 1, 1)) == {} and do.filed({}, AS_OF) == {}
    yearly = companyfacts({"Assets": series([1] * 7, flow=False), "Revenues": [
        {"start": "2023-07-01", "end": "2024-06-30", "val": 400, "filed": "2024-08-09", "accn": "K", "form": "10-K"}]})
    assert do.filed(yearly, AS_OF)["revenue"] == {"value": 400, "period_end": "2024-06-30", "duration": "year"}


def test_checks_hold_a_proxy_to_a_filed_metric_a_verbatim_claim_and_a_stated_confound():
    with sw.vocabulary():
        found = do.filed(issuer(), AS_OF)
        assert sw.check(answer(draft()), CARD, AS_OF, found)[1] == []
        assert "what else moves it" in sw.check(answer(draft(confound=" ")), CARD, AS_OF, found)[1][0]
        assert sw.check(answer(draft(origin="card", confound=None)), CARD, AS_OF, found)[1] == []
        assert "沒有申報 debt_repayments" in sw.check(answer(draft(metric="debt_repayments")), CARD, AS_OF, found)[1][0]
        assert "unknown metrics" in sw.check(answer(draft(metric="ebitda")), CARD, AS_OF, found)[1][0]
        assert "原文" in sw.check(answer(draft(source_text="公司會賣股票")), CARD, AS_OF, found)[1][0]
        assert "事件日之後" in sw.check(answer(draft(period_end="2024-06-30")), CARD, AS_OF, found)[1][0]
        assert sw.check(answer(), CARD, AS_OF, found)[1] and sw.check(answer(draft(), abstain_category="other"),
                                                                    CARD, AS_OF, found)[1]


def test_a_refused_reply_is_retried_and_the_record_has_the_decomposers_shape(tmp_path):
    kept, prompts = store(tmp_path, [answer(draft(metric="debt_repayments")), answer(draft())])
    with sw.vocabulary():
        found = do.filed(issuer(), AS_OF)
        record = sw.write(kept, "run/N01-Terra-Nr4", CARD, EVENT, REPORTS, found)
        book = sp.Playbook.model_validate(sd.playbook(record))
        again = sw.write(kept, "run/N01-Terra-Nr4", CARD, EVENT, REPORTS, found)
    assert (record["status"], record["attempts"], record["writer"], record["core_covered"]) == (
        "translated", 2, sw.VERSION, True)
    assert record["notes"] == [{"direction": "up", "magnitude_from_card": False, "carries_core": True,
                                "origin": "proxy", "confound": draft()["confound"]}]
    assert (book.signposts[0].p_above, book.signposts[0].lower) == (.5, -.05)     # the fixed rule and the default band
    assert "沒有申報 debt_repayments" in prompts[1] and "stock_issuance_proceeds：流量，USD，20（2024-06-30，quarter）" in prompts[0]
    assert "revenue：" not in prompts[0] and "Terra" not in prompts[0] and "Nr4" not in prompts[0]
    assert again == record and len(prompts) == 2 and sd.spend(tmp_path / "out")["cards"] == 1


def test_abstentions_empty_cards_and_issuers_without_filings(tmp_path):
    kept, prompts = store(tmp_path, [answer(abstain_category="non_financial_event", abstain_reason="董事異動"),
                                     answer(draft(source_text="改寫")), answer(draft(source_text="改寫"))])
    with sw.vocabulary():
        found = do.filed(issuer(), AS_OF)
        abstained = sw.write(kept, "run/N01-Terra-Nr4", CARD, EVENT, REPORTS, found)
        invalid = sw.write(kept, "run/N02-Terra-Nr4", CARD, EVENT, REPORTS, found)
        unfiled = sw.write(kept, "run/N03-Terra-Nr4", CARD, EVENT, [], {})
        empty = sw.write(kept, "run/N04-Terra-Nr4", None, EVENT, REPORTS, found)
    assert (abstained["status"], sd.playbook(abstained)["abstain_reason"]) == ("abstained", "non_financial_event: 董事異動")
    assert (invalid["status"], invalid["attempts"]) == ("invalid", 2) and sd.playbook(invalid) is None
    assert (unfiled["status"], unfiled["abstain_category"], unfiled["attempts"]) == ("abstained", "not_filed", 0)
    assert empty["status"] == "no_card" and len(prompts) == 3      # no call without filings or without a card


def test_the_dossier_shows_a_proxy_with_its_confound_and_reads_it_as_cash(tmp_path):
    kept, _ = store(tmp_path, [answer(draft())])
    with sw.vocabulary():
        record = sw.write(kept, "run/N01-Terra-Nr4", CARD, EVENT, REPORTS, do.filed(issuer(), AS_OF))
    before = dict(sp.METRICS)
    dossier = do.build("run/N01-Terra-Nr4", CARD, EVENT, record, issuer(), NOW)    # enters the block by itself
    row = dossier["playbook"]["signposts"][0]
    assert (row["origin"], row["baseline"]["value"], row["valuation"]["channel"]) == ("proxy", 20, "cash")
    assert row["valuation"]["upper"] == {"cash": pytest.approx(1), "per_share": pytest.approx(.01),
                                         "runway_months": pytest.approx(.1)}
    assert row["resolution"] | {"status": "resolved", "zone": "above", "supports": "bull", "actual": 60} == row["resolution"]
    text = do.render(dossier)
    assert "替代指標：清單沒有這句主張的對應科目，改看發行股票所得。它還會受這些因素影響：發行普通股所得也包含" in text
    assert "高於 21.00美元" in text and do.summarize([dossier])["proxy_signposts"] == 1
    assert sp.METRICS == before
    with sw.vocabulary():       # the added names can only be read inside the block
        assert do.single("cost_of_revenue", do.LEVERS) == ("gross_margin", -1)
        assert do.single("stock_issuance_proceeds", do.CHANNELS) == ("cash", 1)
    with pytest.raises(ValueError, match="unknown metrics"):
        do.single("cost_of_revenue", do.LEVERS)


def test_the_command_line_writes_playbooks_into_their_own_folder(tmp_path, monkeypatch, capsys):
    cards = tmp_path / ev.OUTPUT / "run" / "cards"
    cards.mkdir(parents=True)
    (cards / "N01-Terra-Nr4.json").write_text(json.dumps({"card": CARD}, ensure_ascii=False))
    cache = tmp_path / sp.CACHE
    cache.mkdir(parents=True)
    sp.cache_path(cache, "42").write_text(json.dumps(issuer()))
    prompts = []
    monkeypatch.setattr(ev, "load_events", lambda root, study: ([EVENT], "seal"))
    monkeypatch.setattr(ev, "route", lambda model, prompt, schema: (
        prompts.append(prompt) or answer(draft()), {"seconds": 1.0, "cost_usd": .03, "usage": {}}))
    common = ["--study", "dev72", "--run", "run", "--arm", "Nr4", "--root", str(tmp_path)]
    monkeypatch.setattr(sys, "argv", ["stance_dossier", "write", *common])
    do.main()
    assert json.loads(capsys.readouterr().out) | {"calls": 1, "status": {"translated": 1}} \
        == {"calls": 1, "cards": 1, "usd": .03, "usd_per_card": .03, "status": {"translated": 1}}
    assert "你是財報研究員" in prompts[0] and "stock_issuance_proceeds" in prompts[0]
    monkeypatch.setattr(sys, "argv", ["stance_dossier", "build", *common, "--written", "--now", "2024-12-01"])
    do.main()
    summary = json.loads(capsys.readouterr().out)
    assert summary | {"cards": 1, "with_playbook": 1, "proxy_signposts": 1, "resolution": {"resolved": 1}} == summary
    out = tmp_path / do.OUTPUT / "run-Nr4-written"
    assert "替代指標" in (out / "dossiers" / "run--N01-Terra-Nr4.md").read_text()
    assert not (tmp_path / do.OUTPUT / "run-Nr4").exists()      # the decomposer's folder is left alone


def test_an_item_listed_only_when_it_happens_is_asked_as_a_level_and_its_absence_is_shown(tmp_path):
    """"Will the company sell any stock" has the card's own threshold, zero. No sale leaves no fact to settle on."""
    card = CARD | {"invalidation": "此 ATM 計畫未出售任何股票。"}
    any_sale = draft(band="level", lower=0, upper=0, magnitude_from_card=True, baseline="latest_known")
    quiet = issuer()
    quiet["facts"]["us-gaap"]["ProceedsFromIssuanceOfCommonStock"]["units"]["USD"].pop()    # nothing sold in Q3
    for facts, status, late in ((issuer(), "resolved", None), (quiet, "pending", "2024-11-09")):
        kept, _ = store(tmp_path / status, [answer(any_sale)])
        with sw.vocabulary():
            record = sw.write(kept, "run/N01-Terra-Nr4", card, EVENT, REPORTS, do.filed(facts, AS_OF))
        dossier = do.build("run/N01-Terra-Nr4", card, EVENT, record, facts, NOW)
        row = dossier["playbook"]["signposts"][0]
        assert (row["thresholds"], row["magnitude_from_card"]) == ({"lower": 0, "upper": 0}, True)
        assert (row["resolution"]["status"], row["resolution"]["report_without_metric"]) == (status, late)
        assert do.summarize([dossier])["report_without_metric"] == bool(late)
        text = do.render(dossier)
        assert ("該期財報已於 2024-11-09 申報，但讀不到這個科目的當期數字" in text) == bool(late)
    assert row["resolution"]["zone"] is None and "不自動結算" in text      # the quiet quarter is not scored as "none"
    assert "會不會發生" in sw.INSTRUCTION
