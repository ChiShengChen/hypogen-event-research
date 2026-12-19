"""Contract recognition, counterexamples, exact ledger arithmetic and registration."""

import asyncio
import calendar
from copy import deepcopy
from fractions import Fraction
from itertools import product

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_unified import CONTEXT, Model, check, configuration, post

from research_app import settlement, settlement_math
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

POWER = "廠內調班後產出增加，用電合約依"
BACKUP = "缺口另購電力，多餘電力不計價。供需"
SHOP = "退貨期延長至45天，試行櫃擴大，其他櫃維持不變。商場按扣退後銷售額抽成12.5%，折價損失由"
CLAIM = "客戶收件後45天付款。"
TEXT = {
    "energy": POWER + "各時段用電度數乘以費率計費。",
    "peak": POWER + "每月最高30分鐘平均負載計費。",
    "interval": BACKUP + "每三十分鐘結算，不得跨時段互抵。",
    "monthly": BACKUP + "以每月總電量互抵。",
    "brand": SHOP + "品牌吸收。",
    "store": SHOP + "商場全額補償品牌。",
    "individual": CLAIM + "各棟簽認後可分別請領工程款。",
    "joint": CLAIM + "末棟簽認後才可請領各棟工程款。",
}


def report(rule, when="2025-02"):
    return {"target": "測試標的", "horizon": when, "event_text": TEXT[rule]}


def calc(rule, now, before, when="2025-02", **extra):
    r = report(rule, when)
    f = settlement.generate(r)["formula_id"]
    return settlement_math.compute(
        r,
        settlement_math.Worksheet.model_validate(
            {
                "formula_id": f,
                "complete": True,
                "current": now,
                "baseline": before,
                **extra,
            }
        ),
    )


@pytest.mark.parametrize("rule", TEXT)
def test_alternate_wording_is_bound_to_source_and_never_calls_model(rule):
    r = report(rule) | {
        "memory": TEXT["peak"],
        "selected": {"question": TEXT["individual"]},
    }
    model = Model()
    p = settlement.generate(r, model, settlement.Generate())
    assert p["ready"] and p["calls"] == p["max_calls"] == len(model.calls) == 0
    s = p["settlement"]
    assert s["rule"] == rule
    assert p["candidates"][0]["plan"]["confirmed"] is False
    for q in s["evidence"]:
        assert r["event_text"][q["start"] : q["end"]] == q["text"]
    assert all(
        s[k]
        for k in (
            "measure",
            "denominator",
            "window",
            "risk",
            "population",
            "baseline",
            "impact",
        )
    )
    assert p == settlement.generate(report(rule))
    settlement.verify(r, p)
    for key in ["formula_id", "settlement", "candidates"]:
        with pytest.raises(EarningsError):
            settlement.verify(r, p | {key: None})
    for event in (
        "若" + TEXT[rule],
        "並非" + TEXT[rule],
        TEXT[rule] * 2,
        TEXT[rule] + "？",
        TEXT[rule].replace(s["evidence"][-1]["text"], ""),
    ):
        assert not settlement.generate(r | {"event_text": event})["ready"]


@pytest.mark.parametrize(
    "text",
    [
        "【上傳 PDF，文字擷取結果待核對。" + TEXT["monthly"] + "】\n正文缺合約。",
        TEXT["monthly"] + TEXT["individual"],
        TEXT["brand"] + "改按別家抽成23%。",
        TEXT["peak"] + "也按各時段度數及費率收費。",
        TEXT["interval"] + "每月總度數互抵。",
        TEXT["individual"] + "另約定六十天付款。",
        TEXT["interval"].replace("三十", "十十"),
        TEXT["store"].replace("12.5%", "12.5%至20%"),
        TEXT["monthly"].replace("不計價", "折價收購"),
        TEXT["interval"].replace("不得", "容許"),
        TEXT["peak"].replace("30", "0"),
        TEXT["peak"].replace("依每月", "不依每月"),
        TEXT["interval"].replace("三十", "七"),
        TEXT["store"].replace("45天", "多天"),
        TEXT["monthly"] + "字" * 1501,
    ],
)
def test_no_model_fallback_or_unrelated_sources(text):
    p = settlement.generate(
        report("brand") | {"event_text": text, "target": TEXT["individual"]}, Model()
    )
    assert not p["ready"] and p["calls"] == 0 and "formula_id" not in p


def test_price_weighting_and_ratio_of_sums_even_when_no_good_output():
    a = {"id": "2025-02", "good": "100", "peak": "120", "rate": "3"}
    b = {"id": "2024-02", "good": "80", "peak": "100", "rate": "3"}
    # Higher monthly peak but lower per-unit charge.
    result = calc("peak", [a], [b])
    assert result["delta"] == "-0.15"
    assert (
        result["comparison"]["effect"] == "opposite"
        and result["comparison"]["delta"] == "20"
    )
    now = [a, a | {"id": "2025-01", "good": "0", "peak": "10"}]
    base = [b, b | {"id": "2024-01", "good": "0", "peak": "0"}]
    assert calc("peak", now, base, "調整後兩個月")["delta"] == "0.15"
    x = {"id": "2025-02", "good": "100", "usage": "30 70", "rates": "8 2"}
    y = x | {"id": "2024-02", "usage": "70 30"}
    assert calc("energy", [x], [y])["delta"] == "-2.4"
    for change in (
        {"rate": "4"},
        {"peak": "-3"},
        {"id": "2024-02"},
        {"peak": "1e3"},
        {"good": "0"},
    ):
        with pytest.raises(EarningsError):
            calc("peak", [a | change], [b])
    for change in ({"rates": "8 1"}, {"usage": "1"}):
        with pytest.raises(EarningsError):
            calc("energy", [x | change], [y])


def meter(year, load, supply, month=2):
    length = calendar.monthrange(year, month)[1] * 48

    def pad(xs):
        return " ".join(map(str, xs + [0] * (length - len(xs))))

    return {"id": f"{year}-{month:02d}", "load": pad(load), "supply": pad(supply)}


def test_same_gross_gap_different_net_and_mismatch_opposite_signs():
    a = meter(2025, [60, 40], [30, 70])
    b = meter(2024, [60, 40], [30, 40])
    x = calc("interval", [a], [b])
    assert (
        x["current"]["parts"]["逐段正缺口合計（度）"]
        == x["baseline"]["parts"]["逐段正缺口合計（度）"]
        == "30"
    )
    assert x["delta"] == "30"
    assert x["comparison"]["effect"] == "missed" and x["comparison"]["delta"] == "0"
    now = {"id": "2025-02", "load": "100", "supply": "100"}
    before = now | {"id": "2024-02", "supply": "70"}
    assert calc("monthly", [now], [before])["delta"] == "-30"
    # A surplus from another month cannot cancel a deficit.
    assert (
        calc(
            "monthly",
            [now | {"supply": "50"}, now | {"id": "2025-01", "supply": "150"}],
            [before | {"supply": "100"}, before | {"id": "2024-01", "supply": "100"}],
            "調整後兩個月",
        )["delta"]
        == "25"
    )
    for bad in (
        a | {"load": "60 40"},
        a | {"id": "2025-03"},
        a | {"supply": a["supply"] + " 0"},
    ):
        with pytest.raises(EarningsError):
            calc("interval", [bad], [b])
    with pytest.raises(EarningsError):
        calc("monthly", [now], [before], "2025Q1")
    with pytest.raises(EarningsError):
        calc("monthly", [now, now], [before, before])
    with pytest.raises(EarningsError):
        calc("monthly", [now], [before | {"id": "2023-02"}])


def test_interval_identity_equals_smaller_of_deficit_and_surplus():
    for a, b, c, d in product(range(3), repeat=4):
        if a + b == 0:
            continue
        gaps = [a - c, b - d]
        expected = min(sum(max(x, 0) for x in gaps), sum(max(-x, 0) for x in gaps))
        x = settlement_math._electricity(
            "interval", {"minutes": 30}, [meter(2025, [a, b], [c, d])]
        )
        assert x.value == Fraction(100 * expected, a + b)


def test_paid_markdown_and_store_level_difference_in_differences():
    trial = {
        "id": "A",
        "group": "trial",
        "sales": "160",
        "refund": "40",
        "closed": "yes",
    }
    control = trial | {"id": "B", "group": "control", "sales": "110"}
    base = [trial | {"sales": "100"}, control | {"sales": "90"}]
    assert calc("brand", [trial, control], base)["delta"] == "5"

    def paid(r, cost):
        return r | {"settled": "yes", "paid": str(cost)}

    original = [paid(r, 0) for r in base]
    now = [paid(trial, 7), paid(control, 0)]
    result = calc("store", now, original)
    assert result["delta"] == "-2"
    assert (
        result["comparison"]["effect"] == "opposite"
        and result["comparison"]["delta"] == "5"
    )
    for change in (
        {"settled": "no"},
        {"closed": "no"},
        {"paid": "41"},
        {"group": "trial"},
        {"id": "A"},
    ):
        with pytest.raises(EarningsError):
            calc("store", [now[0], now[1] | change], original)
    with pytest.raises(EarningsError):
        calc("store", [trial, control], original)
    with pytest.raises(EarningsError):
        calc("brand", now, base)
    with pytest.raises(EarningsError):
        calc("brand", [trial], base[:1])


def test_claim_clock_and_full_denominator():
    due = {"id": "A", "amount": "80", "age": "70", "receipt": "45", "balance": "60"}
    cleared = due | {"id": "B", "amount": "20", "balance": "0"}
    missing = due | {"id": "C", "receipt": "未收件", "balance": "80"}
    base = [due, cleared, missing]
    x = calc("individual", [due | {"receipt": "46"}, cleared, missing], base)
    assert x["delta"] == "60"
    assert x["comparison"]["effect"] == "missed"
    assert x["current"]["parts"] == {
        "尚未收件金額": "80",
        "尚未收件占比（%）": "44.444444444444",
        "已簽認總額": "180",
        "分子": "60",
        "分母": "100",
    }
    for other in (
        due | {"receipt": "71"},
        due | {"balance": "100"},
        due | {"age": "69"},
        missing,
        missing | {"balance": "30"},
    ):
        with pytest.raises(EarningsError):
            calc("individual", [other], base)
    one = {"id": "1", "amount": "20", "released": "no"}
    two = one | {"id": "2", "amount": "60", "released": "yes"}
    assert calc("joint", [one, two], [one | {"released": "yes"}, two])["delta"] == "25"


def test_worksheet_rejects_cross_binding_coercion_and_extra_columns():
    r = {"id": "1", "released": "yes", "amount": "1"}
    assert calc("joint", [r], [r])["direction"] == "tie"
    for bad in (
        {"complete": False},
        {"formula_id": settlement.generate(report("monthly"))["formula_id"]},
    ):
        with pytest.raises(EarningsError):
            calc("joint", [r], [r], **bad)
    with pytest.raises(EarningsError):
        calc("joint", [r | {"rate": "1"}], [r])
    for change in ({"complete": 1}, {"rate": "1"}, {"current": [r | {"amount": True}]}):
        with pytest.raises(ValidationError):
            settlement_math.Worksheet.model_validate(
                {
                    "formula_id": "a" * 64,
                    "complete": True,
                    "current": [r],
                    "baseline": [r],
                    **change,
                }
            )


def test_http_mcp_revision_registration_and_no_persisted_worksheet(tmp_path):
    db = Store(tmp_path / "db")
    rid = db.create(
        Event(
            event_text=TEXT["individual"],
            research_target=CONTEXT["issuer"],
            research_horizon=CONTEXT["period"],
            as_of="2025-01-01T00:00:00Z",
        ),
        Fixture(),
    )["report_id"]
    path = f"/reports/{rid}/revisions/1/forecast-translation/unified"
    model = Model()
    with TestClient(create_app(db, model)) as api:
        hint = api.get(path).json()
        assert hint["settlement_hint"]["title"] and not hint["pools"]
        assert (
            api.post(path + "/settlement", json={"rule": "individual"}).status_code
            == 422
        )
        pool = post(api, path + "/settlement", {})
        assert pool["settlement"]["terms"]["days"] == 45
        plan = pool["candidates"][0]["plan"]
        row = {
            "id": "private",
            "age": "70",
            "receipt": "47",
            "balance": "5",
            "amount": "100",
        }
        payload = {
            "formula_id": pool["formula_id"],
            "current": [row],
            "baseline": [row | {"receipt": "45"}],
            "complete": True,
        }
        before = api.get(path).json()
        assert (
            api.post(
                path + "/settlement/compute", json=payload | {"complete": False}
            ).status_code
            == 422
        )
        result = post(api, path + "/settlement/compute", payload)
        assert result["delta"] == "5" and "private" not in str(result)
        assert before == api.get(path).json() and before["pools"] == [pool]
        settings = configuration(pool)
        settings.update(settings=settings["settings"][:1], size=1)
        assert post(api, path + "/preview", settings)["state"]["next_id"] == "C1"
        assert (
            api.post(path + "/start", json=settings | {"confirmed": False}).status_code
            == 422
        )
        start = post(api, path + "/start", settings)
        obs = check(metric=plan["metric"], unit=plan["unit"])
        done = post(api, path + "/" + start["key"] + "/observe", obs)
        assert done["state"]["posterior"]["C1"] == pytest.approx(0.9)
        assert api.get(path).json()["sessions"][0]["state"] == done["state"]

    async def via_mcp():
        server = create_server(db, model)
        args = {"report_id": rid, "revision": 1}
        for _ in range(2):
            _, saved = await server.call_tool(
                "unified_settlement", args | {"request_id": "local-contract"}
            )
            assert saved == pool
        _, work = await server.call_tool(
            "unified_settlement_compute", args | {"inputs": deepcopy(payload)}
        )
        assert work == result

    asyncio.run(via_mcp())
    assert not model.calls


def test_unchanged_ratio_does_not_validate_a_rising_total():
    a = {"id": "2025-02", "peak": "20", "rate": "1", "good": "20"}
    b = {"id": "2024-02", "peak": "10", "rate": "1", "good": "10"}
    result = calc("peak", [a], [b])
    assert result["delta"] == "0" and result["comparison"]["effect"] == "vanished"
    result = calc("peak", [a | {"good": "15"}], [b])
    assert result["comparison"]["effect"] == "same_sign"


def test_snapshot_arithmetic_changes_with_source_clauses():
    from research.hypogen2.settlement import replay

    results = replay.run()
    assert results == replay.read(replay.HERE / "results.json")
    assert all(
        results["examples"][k]["synthetic"]["comparison"]["effect"]
        in ("opposite", "missed")
        for k in ("36b", "43b", "51b", "58a")
    )
