"""The adaptive layer changes notation only. P4 registration still validates each result."""

from collections import Counter
from copy import deepcopy

import pytest

from research.hypogen2.unified.study import HERE, packets, read
from research_app import contrast
from research_app import mechanism_discovery as discovery
from research_app.adaptive_numbers import normalize_answer
from research_app.earnings import EarningsError

REPORT = {
    "target": "七星運輸",
    "event_text": "加班車集中在下午三至五時，逐車記錄工時。工時額度拆成兩班各半。",
    "horizon": "2027年第三季",
}
PROPOSAL = {
    "clue": "加班車集中在下午三至五時",
    "metric": "15至17時增加的工時",
    "unit": "小時",
    "baseline": "同線去年同期",
    "upper_mechanism": "加開班次",
    "upper_reason": "需多安排司機",
    "lower_mechanism": "縮短路線",
    "lower_reason": "往返時間下降",
    "source": "派車紀錄",
    "assumption": "車速不變",
    "confounder": "施工改道",
    "switch_if": "若改用大型車",
    "alternative_metric": "每班乘客數",
}


def answer(**changes):
    return {"proposal": PROPOSAL | changes, "gap": ""}


def test_archived_replies_replay_with_original_strict_checks_and_unchanged_clues():
    edited = Counter()
    unchanged = 0
    for writer, rows in packets()[1].items():
        replies = read(HERE / f"{writer}.json")
        for event, raw in zip(rows, replies, strict=True):
            assert raw.pop("id") == event["id"]
            report = {
                "event_text": event["event"],
                "target": event["issuer"],
                "horizon": event["period"],
            }
            saved = deepcopy(raw)
            result, edits = normalize_answer(report, raw)
            assert raw == saved and result is not raw
            assert result["proposal"] is not raw["proposal"]
            assert result["proposal"]["clue"] == raw["proposal"]["clue"]
            assert normalize_answer(report, result) == (result, [])
            if edits:
                with pytest.raises(EarningsError, match="數量"):
                    discovery.build(report, raw)
                for row in edits:
                    assert set(row) == {"field", "before", "after", "kind"}
                    assert all(isinstance(x, str) and x for x in row.values())
                    assert row["before"] in raw["proposal"][row["field"]]
                    assert row["after"] in result["proposal"][row["field"]]
                    edited[row["kind"]] += 1
            else:
                assert result == raw
                unchanged += 1
            plan = discovery.build(report, result)["plan"]
            contrast.original(report, contrast.Plan.model_validate(plan))
    assert unchanged == 39
    assert edited == {"clock": 3, "period": 4, "unit": 1, "half": 2}


def test_same_quarter_exact_window_and_minute_conversion_can_coexist():
    raw = answer(metric="15時起至17時前累計分鐘／60", baseline="2027Q3對去年同期")
    result, edits = normalize_answer(REPORT, raw)
    assert result["proposal"]["metric"] == "下午三時起至五時前累計分鐘換算為小時"
    assert result["proposal"]["baseline"] == "2027年第三季對去年同期"
    assert {e["kind"] for e in edits} == {"clock", "period", "unit"}
    discovery.build(REPORT, result)


@pytest.mark.parametrize(
    "change",
    [
        {"metric": "15至18時增加的工時"},
        {"metric": "3至5時增加的工時"},
        {"metric": "15至17時半增加的工時"},
        {"metric": "115至17時增加的工時"},
        {"metric": "上午15至17時增加的工時"},
        {"metric": "百分之15至17時增加的工時"},
        {"metric": "15至17時增收15元"},
        {"baseline": "2028第三季對去年同期"},
        {"baseline": "2027第四季對去年同期"},
        {"baseline": "2027萬元"},
        {"baseline": "2027Q3萬元"},
        {"baseline": "2027Q3%"},
        {"baseline": "分鐘再除以60", "unit": "元"},
        {"baseline": "分鐘／60", "unit": "元／小時"},
        {"baseline": "分鐘／60", "unit": "分鐘"},
        {"baseline": "分鐘／60.5"},
        {"baseline": "分鐘／60,000"},
        {"baseline": "分鐘除以60元"},
        {"baseline": "每分鐘／60"},
        {"baseline": "計酬額／分鐘／60"},
        {"baseline": "秒數除以60"},
        {"baseline": "風險除以60"},
        {"metric": "工時額度X，風險值R/2"},
        {"metric": "工時額度X，風險值X/2%"},
        {"metric": "工時額度X，增額X/2元"},
        {"metric": "工時額度X，X/2.5"},
        {"metric": "工時額度X，X/20"},
        {"metric": "工時額度X，X/2，超額加收2元"},
        {"switch_if": "風險達60%時改查"},
        {"alternative_metric": "15元折扣使用率"},
    ],
)
def test_unsupported_values_survive_normalization_and_are_rejected(change):
    result, _ = normalize_answer(REPORT, answer(**change))
    with pytest.raises(EarningsError, match="數量"):
        discovery.build(REPORT, result)


@pytest.mark.parametrize(
    "metric",
    [
        "工時額度X，收入/X/2",
        "工時額度X，收入／ X／2",
        "工時額度X，收入÷X/2",
        "工時額度X，收入除以 X/2",
        "獎金額度X，預算X/2",
        "獎金額度X，X/2",
        "額度X，X/2",
    ],
)
def test_no_regrouping_or_borrowing_a_split_for_a_different_quantity(metric):
    raw = answer(metric=metric)
    assert normalize_answer(REPORT, raw) == (raw, [])
    with pytest.raises(EarningsError, match="數量"):
        discovery.build(REPORT, raw)


@pytest.mark.parametrize(
    "statement",
    [
        "工時額度拆成兩班但並非各半",
        "工時額度沒有拆成兩班各半",
        "假如工時額度拆成兩班各半",
        "若續約，工時額度拆成兩班各半",
        "工時額度拆成兩班各半，僅是假設",
        "工時額度拆成兩班各半嗎？",
    ],
)
def test_require_affirmative_split(statement):
    report = REPORT | {"event_text": PROPOSAL["clue"] + "。" + statement + "。"}
    raw = answer(metric="工時額度X，X/2")
    assert normalize_answer(report, raw) == (raw, [])
    with pytest.raises(EarningsError, match="數量"):
        discovery.build(report, raw)


def test_source_must_be_event_body_and_the_split_must_be_explicit():
    raw = answer(metric="工時額度X，分班上限X/2")
    normalized, edits = normalize_answer(REPORT, raw)
    assert [e["kind"] for e in edits] == ["half"]
    discovery.build(REPORT, normalized)
    report = REPORT | {
        "event_text": "【上傳 PDF，文字擷取結果待核對。工時額度拆成兩班各半】\n"
        + PROPOSAL["clue"]
        + "，每半月核算一次工時額度。",
        "evidence": [{"quote": "工時額度拆成兩班各半"}],
    }
    assert normalize_answer(report, raw) == (raw, [])
    with pytest.raises(EarningsError, match="數量"):
        discovery.build(report, raw)


def test_no_repair_of_clue_or_abstention():
    raw = answer(clue="加班車集中在15至17時")
    result, _ = normalize_answer(REPORT, raw)
    assert result["proposal"]["clue"] == raw["proposal"]["clue"]
    with pytest.raises(EarningsError, match="逐字"):
        discovery.build(REPORT, result)
    abstention = {"proposal": None, "gap": "未列出15至17時的紀錄"}
    assert normalize_answer(REPORT, abstention) == (abstention, [])
