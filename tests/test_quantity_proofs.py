"""Source-backed quantity checks must not weaken default P4 or the registration path."""

import asyncio
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient
from test_economic_focus import LOCAL, SPEC
from test_unified import (
    ABSTAIN,
    CONTEXT,
    EVENT,
    FIRST,
    Model,
    check,
    configuration,
    post,
    proposal,
)

from research_app import contrast, unified_pool
from research_app import economic_focus as focus
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

ONCE = focus.Generate(direct_first=True, retry_invalid=False, verify_quantities=True)
RETRY = focus.Generate(direct_first=True, verify_quantities=True)
INTERVAL = "各線每二十分鐘統計載客人數。"
DRAFT = proposal(FIRST | {"metric": "每20分鐘搭乘人次年差"})


def run(event, metric, *, unit="元", **kwargs):
    data = LOCAL | {"event_text": EVENT + event}
    answer = proposal(FIRST | {"metric": metric, "unit": unit} | kwargs)
    model = Model(answer)
    original = deepcopy(answer)
    result = focus.generate(data, model, ONCE)
    assert result["calls"] == result["max_calls"] == len(model.calls) == 1
    assert model.calls == [
        (unified_pool.ROUTES["direct"], CONTEXT | {"event": EVENT + event})
    ]
    assert answer == original
    return result


@pytest.mark.parametrize(
    ("event", "metric", "rule"),
    [
        ("每二十分鐘結算", "每20分鐘筆數季差", "duration"),
        ("電表每十五分鐘記帳", "按15 分鐘取峰值月差", "duration"),
        ("觀察兩小時。", "滿2小時合格率差", "duration"),
        ("須於一百零五天內付款", "超過105天才結清的餘額", "duration"),
        ("費率百分之十二。", "退款額×12%減運費", "percent"),
        ("每戶訂費的四成分給創作者。", "每月計訂費×40%×播放占比", "share"),
        ("按實售金額抽三成。", "實售額×70%－成本", "net"),
        ("按成交額抽兩成。", "成交額×80%－成本", "net"),
        ("包材可用30天，逾期再過15天才列失。", "屆滿第45天仍未還的箱數", "elapsed"),
        ("使用期為12天，逾期再過3天才罰款。", "屆滿第15天未還人次差", "elapsed"),
        ("按每批增重1.4倍配料", "實耗量－1.4×（新重減舊重）", "factor"),
        ("晚間每度七元。", "晚間度數×7", "tariff"),
        ("加付兩萬元。", "（營收減租金）－20,000", "money"),
        ("每度虧0.09元。", "M－(0.09－M)", "money"),
    ],
)
def test_evidence_keeps_text_and_offsets(event, metric, rule):
    result = run(event, metric)
    assert result["ready"]
    (card,) = result["candidates"]
    assert card["plan"]["metric"] == metric and not card["plan"]["confirmed"]
    (proof,) = card["quantity_evidence"]
    assert proof["rule"] == rule and proof["field"] == "metric"
    assert metric[proof["start"] : proof["end"]] == proof["term"]
    assert (EVENT + event)[proof["source_start"] : proof["source_end"]] == proof[
        "source"
    ]
    assert proof["equivalence"] and result["focus"]["edits"] == []


@pytest.mark.parametrize(
    ("source", "metric"),
    [
        ("每十五分鐘", "按15天觀察"),
        ("每十五分鐘", "按15小時觀察"),
        ("每十五分鐘", "只加15"),
        ("每十五分鐘", "滿15分鐘且加15元"),
        ("每十五分鐘", "按-15分鐘計"),
        ("每十五分鐘", "15分鐘乘15"),
        ("每十五分鐘", "按負15分鐘計"),
        ("每十五分鐘", "按0.15分鐘計"),
        ("每十五分鐘", "按15分鐘半計"),
        ("每十五分鐘", "按15分鐘30秒計"),
        ("每十五分鐘", "按15分鐘，另加99%"),
        ("每十五分鐘", "按15分鐘，另加15%"),
        ("每十五分鐘", "按15分鐘，另加15"),
        ("每十五分鐘", "每1,015分鐘"),
        ("每十五分鐘", "型號15分鐘"),
        ("每十五分鐘", "估計1e15分鐘"),
        ("每十五分鐘", "約15分鐘"),
        ("每十五分鐘", "每15分鐘至30分鐘"),
        ("每一百十五分鐘", "每15分鐘差"),
        ("每十五分鐘半", "每15分鐘差"),
        ("每十五分鐘一次，其他組每十五分鐘一次", "每15分鐘差"),
        ("假設每十五分鐘結算。", "每15分鐘差"),
        ("並非十五分鐘。", "每15分鐘差"),
        ("每十五分鐘嗎？", "每15分鐘差"),
        ("未確認每十五分鐘結算。", "每15分鐘差"),
        ("每小時十五元", "每15分鐘差"),
        ("改為三十天。", "滿3天"),
        ("百分之五十", "抽5%"),
        ("百分之五點八", "抽5%"),
        ("百分之五", "抽5個百分點"),
        ("訂費的四成", "租金×40%"),
        ("訂費的四成", "訂費×60%"),
        ("按實售金額抽三成。", "牌價×70%"),
        ("打七折。", "實售額×70%"),
        ("按實售金額抽三成五。", "實售額×70%"),
        ("按實售金額抽三成。", "實售額×71%"),
        ("每批可用30天，另觀察15天。", "屆滿第45天"),
        ("每批可用30天，逾期再過15天。", "屆滿第44天"),
        ("每批可用30天，逾期再過15天。", "折讓45天"),
        ("可用30天，逾期再過15天半。", "屆滿第45天"),
        ("用量為1.4倍", "差額為－1.4"),
        ("用量為1.4倍", "－1.4×（增重）"),
        ("用量為11.4倍", "實耗量－1.4×（增重）"),
        ("用量為1.4元", "實耗量－1.4×（增重）"),
        ("日間每度七元", "夜間度數×7"),
        ("日間每度七元", "日間度數×8"),
        ("日間每度七元", "日間度數×7%"),
        ("日間每度七元", "日間度數×7萬"),
        ("加付兩萬元。", "（營收減租金）－20,001"),
        ("加付兩萬元。", "（營收減租金）－2,000"),
        ("加付兩萬元。", "－20,000"),
        ("加付兩萬元。", "（營收減租金）－20,000%"),
        ("加付兩萬美元。", "（營收減租金）－20,000"),
        ("少0.09元。", "每月新增0.09後的差額"),
    ],
)
def test_unsupported_or_ambiguous_source_is_still_invalid(source, metric):
    pool = run(source, metric)
    assert not pool["ready"] and not pool["candidates"]
    assert pool["attempts"][0]["status"] == "invalid"


def test_multiple_occurrences_across_fields_and_units_are_checked_separately():
    event = "按白天每度九元、晚間每度兩元計費。電表每十五分鐘記錄。"
    metric = "（白天度數×9＋晚間度數×2）除產量"
    pool = run(
        event,
        metric,
        unit="元／箱",
        baseline="每15分鐘對每15分鐘",
        alternative_metric="每15分鐘平均功率",
    )
    log = pool["candidates"][0]["quantity_evidence"]
    assert [p["term"] for p in log] == ["9", "2", "15分鐘", "15分鐘", "15分鐘"]
    assert [p["field"] for p in log] == ["metric"] * 2 + ["baseline"] * 2 + [
        "alternative_metric"
    ]
    assert log[2]["start"] != log[3]["start"]
    assert not run(event, metric.replace("×2", "×9"))["ready"]
    assert not run(event, metric, unit="美元")["ready"]
    assert not run(event, metric, lower_reason="若每15分鐘價格上升，利潤下滑")["ready"]
    assert not run(event, metric, source="另一份未核對來源15分鐘")["ready"]
    assert not run(event, metric, clue="非原文中的線索")["ready"]


def test_no_metadata_inference_or_hiding_another_guard():
    report = LOCAL | {
        "target": "每二十分鐘",
        "evidence": [INTERVAL],
        "world_memory": {"old": INTERVAL},
    }
    assert not focus.generate(report, Model(DRAFT), ONCE)["ready"]
    assert not run(
        INTERVAL, "每20分鐘載客人次差", lower_mechanism=FIRST["upper_mechanism"]
    )["ready"]
    assert not run(
        INTERVAL, "每20分鐘載客人次差", alternative_metric="每20分鐘載客人次差"
    )["ready"]
    assert not run(INTERVAL, "每20分鐘載客人次差", unit="---")["ready"]


def test_retry_only_after_full_failure_never_sends_rejection_or_evidence():
    report = LOCAL | {"event_text": EVENT + INTERVAL}
    for config, first, count, ready in (
        (ONCE, proposal(FIRST | {"metric": "每19分鐘人次差"}), 1, False),
        (focus.Generate(direct_first=True, retry_invalid=False), DRAFT, 1, False),
        (focus.Generate(direct_first=True), DRAFT, 2, True),
        (RETRY, DRAFT, 1, True),
        (RETRY, ABSTAIN, 1, False),
        (RETRY, {}, 2, True),
        (RETRY, proposal(FIRST | {"metric": "每20分鐘乘9876元"}), 2, True),
    ):
        model = Model(first, proposal(SPEC))
        pool = focus.generate(report, model, config)
        assert pool["calls"] == len(model.calls) == count and pool["ready"] == ready
        assert all(x == CONTEXT | {"event": EVENT + INTERVAL} for _, x in model.calls)
        if count == 2:
            assert pool["candidates"][0]["route"] == "focus"
            assert "9876" not in str(pool) and "quantity_evidence" not in str(pool)
    assert not focus.generate(LOCAL | {"target": ""}, Model(), ONCE)["calls"]
    for option in [ONCE, RETRY]:
        old = focus.generate(
            report, Model(proposal(FIRST)), focus.Generate(direct_first=True)
        )
        new = focus.generate(report, Model(proposal(FIRST)), option)
        assert old["candidates"] == new["candidates"]


def test_focus_can_combine_calendar_and_quantity_without_weakening_impact():
    spec = SPEC | {"window": "2025年第1季每20分鐘", "measure": "每20分鐘總搭乘人次"}
    report = LOCAL | {"event_text": EVENT + INTERVAL}
    assert not focus.generate(report, Model(proposal(spec)), focus.Generate())["ready"]
    for body in (focus.Generate(verify_quantities=True), RETRY):
        model = Model(*([{}] if body.direct_first else []), proposal(spec))
        pool = focus.generate(report, model, body)
        assert pool["calls"] == 1 + int(body.direct_first)
        assert pool["focus"]["specification"]["window"] == spec["window"]
        assert pool["focus"]["edits"][0]["kind"] == "period"
        assert len(pool["candidates"][0]["quantity_evidence"]) == 2
    bad = proposal(spec | {"impact": "約增加99元"})
    assert not focus.generate(
        report, Model(bad), focus.Generate(verify_quantities=True)
    )["ready"]


def test_preview_recomputes_proof_never_trusts_saved_quantity_or_model_fields():
    report = LOCAL | {"event_text": EVENT + INTERVAL, "as_of": "2025-01-01T00:00:00Z"}
    pool = focus.generate(report, Model(DRAFT), ONCE)
    card = pool["candidates"][0]
    plan = contrast.Plan.model_validate(card["plan"])
    log = card["quantity_evidence"]
    with pytest.raises(EarningsError, match="數量"):
        contrast.original(report, plan)
    contrast.preview(report, plan, quantity_evidence=log)
    for key, value in [
        ("source", "二十天"),
        ("start", 0),
        ("source_end", 0),
        ("term", "90分鐘"),
    ]:
        with pytest.raises(EarningsError, match="數量核對"):
            contrast.preview(report, plan, quantity_evidence=[log[0] | {key: value}])
    with pytest.raises(EarningsError, match="數量"):
        contrast.preview(
            report,
            plan.model_copy(update={"metric": "每90分鐘人次差"}),
            quantity_evidence=log,
        )
    assert not focus.generate(report, Model(DRAFT | {"quantity_evidence": log}), ONCE)[
        "ready"
    ]


def test_http_registration_settlement_reload_and_mcp_idempotency(tmp_path):
    db = Store(tmp_path / "db")
    event = Event(
        event_text=EVENT + INTERVAL,
        research_target=CONTEXT["issuer"],
        research_horizon=CONTEXT["period"],
        as_of="2025-01-01T00:00:00Z",
    )
    rid = db.create(event, Fixture())["report_id"]
    path = f"/reports/{rid}/revisions/1/forecast-translation/unified"
    model = Model(DRAFT, DRAFT)
    body = ONCE.model_dump()
    with TestClient(create_app(db, model)) as api:
        for field in ("verify_quantities", "retry_invalid"):
            for bad in (None, 1, "false"):
                assert (
                    api.post(path + "/focus", json=body | {field: bad}).status_code
                    == 422
                )
        assert (
            api.post(path + "/focus", json=body | {"quantity_evidence": []}).status_code
            == 422
        )
        assert model.calls == []
        pool = post(api, path + "/focus", body)
        card = pool["candidates"][0]
        assert card["quantity_evidence"][0]["source"] == "二十分鐘"
        config = configuration(pool)
        config.update(settings=config["settings"][:1], size=1)
        assert post(api, path + "/preview", config)["state"]["next_id"] == "C1"
        assert api.post(path + "/start", json=config | {"confirmed": False}).is_error
        record = post(api, path + "/start", config)
        observation = check(metric=card["plan"]["metric"])
        end = post(api, path + "/" + record["key"] + "/observe", observation)
        assert end["state"]["posterior"]["C1"] == pytest.approx(0.9)
        assert api.get(path).json()["pools"] == [pool]
    server = create_server(db, model)

    async def use():
        args = dict(body, report_id=rid, revision=1, request_id="numeric-evidence")
        _, first = await server.call_tool("unified_focus", args)
        _, again = await server.call_tool("unified_focus", args)
        assert first == again == pool

    asyncio.run(use())
    assert len(model.calls) == 2


@pytest.mark.parametrize(
    "other",
    [
        "2025Q3",
        "2025年第3季",
        "2025-03-24",
        "機型A3",
        "標籤ID-3",
        "逾3小時",
        "等待3分鐘",
        "分為3組",
    ],
)
def test_coefficient_cannot_come_from_a_label_or_unrelated_quantity(other):
    text = other + "。日間每度五元、夜間每度兩元。"
    assert not run(text, "（日間度數×5＋夜間度數×3）")["ready"]
    assert run(text, "（日間度數×5＋夜間度數×2）")["ready"]


def test_no_borrowing_numeric_suffixes_from_other_fields_or_the_next_unit():
    assert not run("工時20小時。", "每20分鐘搭乘人次差")["ready"]
    assert not run("每票收入少0.09元。", "每日新增0.09")["ready"]
    report = LOCAL | {"target": "青橋8", "event_text": "青橋8。" + EVENT + INTERVAL}
    bad = proposal(FIRST | {"metric": "每20分鐘收入－8"})
    result = focus.generate(report, Model(bad), ONCE)
    assert not result["ready"]
    assert not run("每十五分鐘計。", "每15分鐘營收增加3%")["ready"]


def test_invalid_direct_reports_only_unmatched_quantities_and_does_not_leak_rejected_answer():
    pool = run(INTERVAL, "敏感草稿每21分鐘銷售額")
    assert pool["focus"]["unmatched"] == [{"field": "metric", "values": ["21分鐘"]}]
    assert "敏感草稿" not in str(pool)


def test_number_guard_cannot_rescue_another_role_or_hidden_signed_value():
    assert not run("本季為2025Q1。" + INTERVAL, "每20分鐘搭乘人次差乘1")["ready"]
    assert not run("本季為2025Q1。" + INTERVAL, "每20分鐘搭乘人次差乘2025Q1%")["ready"]
    assert not run("本季為2025Q1。" + INTERVAL, "每20分鐘搭乘人次差減1.5")["ready"]
    assert not run("實付美元兩萬元。", "（營收減運費）－20,000")["ready"]
    assert not run("躉購負1.4倍", "用量－1.4×（生產量）")["ready"]


def test_materialized_proof_is_required_for_an_opted_in_pool():
    report = LOCAL | {"event_text": EVENT + INTERVAL, "as_of": "2025-01-01T00:00:00Z"}
    pool = focus.generate(report, Model(DRAFT), ONCE)
    plan = contrast.Plan.model_validate(pool["candidates"][0]["plan"])
    with pytest.raises(EarningsError, match="數量核對"):
        contrast.preview(report, plan, quantity_evidence=[])
