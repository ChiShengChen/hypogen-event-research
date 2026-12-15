"""Point-in-time and unit regression tests for the deterministic V18 financial layer."""

from copy import deepcopy
import json
from pathlib import Path

import pytest

from research_app.auto_finance import analyze
from research_app.research import build_context
from research_app.schema import Event

ROOT = Path(__file__).resolve().parents[1]
ASML = "research_app/examples/asml-q3.json"
FEE = "research/adaptive_generation/v17/costco.json"


def event(path):
    return Event.model_validate_json((ROOT / path).read_text(encoding="utf-8"))


def unverified(text):
    return analyze({"event_text": text})["calculations"]


def test_fee_is_relative_to_renewals_and_excludes_reward_cap():
    report = build_context(event(FEE))
    before = deepcopy(report)
    result = analyze(report)
    assert before == report and json.loads(json.dumps(result)) == result
    rows = result["calculations"]
    assert [c["value"] for c in rows] == ["+8.33%", "-7.69%", "+8.33%", "-7.69%"]
    assert all(c["evidence_ids"] == ["fee:terms"] for c in rows)
    assert "65 − 5" in rows[0]["formula"] and "120 ÷ 130" in rows[3]["formula"]
    assert "購物毛利" in rows[1]["assumption"] and "全期收入" in rows[1]["assumption"]
    assert "獎勵" not in "".join(c["label"] for c in rows)


def test_guidance_sensitivity_and_no_double_counting_or_lookahead():
    ctx = build_context(event(ASML))
    rows = analyze(ctx)["calculations"]
    assert [c["value"] for c in rows if c["evidence_ids"] == ["asml-q3:guidance"]] == [
        "+3.25億歐元",
        "169億歐元",
    ]
    assert sum("季變化率" in r["label"] for r in rows) == 1
    assert all("asml-q4" not in r["evidence_ids"][0] for r in rows)
    assert "市場共識" in next(c["assumption"] for c in rows if c["value"] == "+3.25億歐元")
    # The time-series comparison also works without analyst-supplied calculations.
    ctx["disclosed_calculations"] = []
    assert any(c["value"] == "-52.7%" for c in analyze(ctx)["calculations"])


@pytest.mark.parametrize(
    "patch",
    [
        {"published_at": "2026-01-02T00:00:00Z"},
        {"obtained_at": "2026-02-02T00:00:00Z"},
        {"obtained_at": "2021-10-14T00:00:00Z"},
        {"kind": "scenario"},
        {"synthetic": True},
        {"kind": "unspecified"},
        {"published_at": None},
    ],
)
def test_untrusted_sources_do_not_leak_into_structured_or_raw_outputs(patch):
    ctx = build_context(event(ASML))
    ctx["event_text"] = "年費由60至65元。"
    for row in ctx["evidence"]:
        row.update(patch)
    out = analyze(ctx)
    assert len(out["calculations"]) == 2 and out["gaps"]
    for row in out["calculations"]:
        assert "未核實" in row["assumption"] and row["evidence_ids"] == []
    assert "7,467" not in str(out) and "52.7" not in str(out)


def test_no_unverified_input_blended_with_disclosures():
    ctx = build_context(event(FEE))
    ctx["event_text"] = "年費由1至999元。"
    assert "999" not in str(analyze(ctx))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("年度會員費從60漲至65元。", ["+8.33%", "-7.69%"]),
        ("Monthly subscription price from $2.50 to $4.", ["+60%", "-37.5%"]),
        ("Annual membership fees increase by $5 to $65.", ["+8.33%", "-7.69%"]),
        ("單價從80降至64元。", ["-20%", "+25%"]),
        ("Revenue will be between €30 and €35 billion.", ["+€0.325 billion"]),
        ("Q3 revenue was $825 million, operating margin was 21%.", ["+$8.25 million", "$173.25 million"]),
        ("Revenue: EUR 300 million, gross margin: 32%.", ["+EUR 3 million", "EUR 96 million"]),
        ("本季營收100億元，毛利率 40%，營業利益率20%。", ["+1億元", "40億元", "20億元"]),
        ("Q2 and Q3 revenue were $10 million and $12 million, respectively.", ["+20%"]),
        ("每件售價100元，單位變動成本60元，固定成本1,001元。", ["26 件"]),
        ("Unit price $120, variable cost per unit $75, fixed costs $4500.", ["100 單位"]),
        ("每批售價99美元、每批變動成本100美元、固定成本500美元。", ["無正獲利量"]),
    ],
)
def test_generalized_financial_arithmetic(text, expected):
    assert [r["value"] for r in unverified(text)] == expected


@pytest.mark.parametrize(
    "text",
    [
        "每件售價100元，變動成本60元，固定成本1,000元。",
        "每件售價100元，每件變動成本60元，固定成本1,000萬元。",
        "每件售價100元，每批變動成本60元，固定成本1,000元。",
        "Unit price $100, unit variable cost $40, fixed costs €1,000.",
        "每件售價100元，每件變動成本60元，固定成本1,000美元。",
        "股價從60漲至65元。",
        "Share price increased from $30 to $50.",
        "售價從100歐元漲到130美元。",
        "月費由5%升至7%。",
        "年費增加5至5。",
        "Revenue of $30 billion to €35 billion.",
        "Revenue guidance $1 billion to $2 million.",
        "Revenue rose by $50 million.",
        "Revenue from $10 million to $30 million.",
        "Revenue of 30 to 35 billion.",
        "營收預測由10億元調整為5億元。",
        "營收年增20%，毛利率30%。",
        "Q1 與 Q3 的淨新增訂單分別為 100 與 120 百萬美元。",
        "Q2與Q3的營收分別為0與100百萬日圓。",
        "年費由60.00調升至65.2390000001。",
        "營收為 USD 100 歐元。",
    ],
)
def test_ambiguous_terms_and_incompatible_units_are_skipped(text):
    assert not unverified(text)


def test_no_profit_bridge_across_periods_or_segments():
    rows = unverified("本季營收為30億美元，全年毛利率達30%。")
    assert len(rows) == 1 and rows[0]["value"] == "+0.3億美元"
    assert not unverified("總營收 100 億元、服務營收 20 億元、毛利率 40%。")
    rows = analyze(build_context(event("research_app/examples/asml-earnings.json")))["calculations"]
    assert not any(r["value"] == "799.27百萬歐元" for r in rows)


def test_explicit_lot_model_requires_visible_reference():
    source = event("research_app/fixtures/shutdown.json")
    assert not analyze(build_context(source))["calculations"]
    basis = source.documents[1]
    basis.synthetic, basis.kind = False, "disclosure"
    rows = analyze(build_context(source))["calculations"]
    assert [r["value"] for r in rows] == ["6000000 TWD", "400 批"]
    assert all("輸入情境" in r["assumption"] and r["evidence_ids"] == ["financials:1"] for r in rows)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("營收 250 億元，毛利 100 億元，營業利益 30 億元。", ["+2.5億元", "40%", "12%"]),
        (
            "Revenue of $100 million, gross profit of $20 million, operating income of $5 million.",
            ["+$1 million", "20%", "5%"],
        ),
        ("銷貨公司營收8億元、銷貨成本6億元。", ["+0.08億元", "2億元"]),
        ("Net sales €15 million, cost of sales €17 million.", ["+€0.15 million", "-€2 million"]),
        ("Revenue of $100 million, gross profit of €20 million.", ["+$1 million"]),
        ("營收 100 億元，營業利益 5 至 8 億元。", ["+1億元"]),
        ("營收 100 億元，去年毛利 20 億元。", ["+1億元"]),
        ("營收 100 億元，營業利益 5 百萬元。", ["+1億元"]),
    ],
)
def test_profit_bridges_require_adjacent_like_units(text, expected):
    assert [r["value"] for r in unverified(text)] == expected


@pytest.mark.parametrize(
    "text", ["Cost of sales €17 million.", "deferred revenue $3 billion.", "遞延營收 7 億元。"]
)
def test_never_treat_sales_cost_and_deferred_sales_as_revenue(text):
    assert not unverified(text)
