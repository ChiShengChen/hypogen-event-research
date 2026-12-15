"""Independent selector controls. No external models, network or financial advice."""
from copy import deepcopy
from itertools import permutations, product
import operator

import pytest

from research_app.auto_select import select


def row(name="續訂", **changes):
    return {
        "stance": "正向",
        "axis": "volume",
        "driver": name,
        "scope": "美國",
        "period": "下一季",
        "metric": name + "增速",
        "source": "營運季報",
        "baseline": "未調價時續訂量持平",
        "question": name + "能否增加營益？",
        "counter_question": "是否只是其他市場的影響？",
        "mechanism": name + "提高固定成本分攤效率",
        "rival": "產品組合變化",
        "expected": "增速高於０％",
        "alternative": "增速小於或等於0%",
        "update": "支持續訂帶動",
        "alternative_update": "降低量增預期",
        "profit_flip": "增量貢獻低於支出則減利",
        "action": "ask",
        "evidence_ids": ["d:1"],
        "proxy": False,
        "effort": "low",
        "impact": "high",
        **changes,
    }


def test_score_and_empty():
    assert select([]) == {"selected": [], "rejected": [], "top_tied": False, "cutoff_tied": False}
    for limit in (True, 0, 7, 2.5):
        with pytest.raises(ValueError):
            select([row()], limit=limit)
    assert select([row()])["selected"][0]["score"] == 100
    for field, value, penalty in (
        ("impact", "medium", 10), ("effort", "high", 15), ("proxy", True, 12),
        ("evidence_ids", [], 10), ("action", "wait", 5),
    ):
        assert select([row(**{field: value})])["selected"][0]["score"] == 100 - penalty
    nonlinear = row(expected="兩個市場的產品組合均改變", alternative="僅一個市場組合改變")
    assert select([nonlinear])["selected"][0]["score"] == 94
    different_labels = row(expected="營益增速>0%", alternative="營收增速<=0%")
    assert select([different_labels])["selected"][0]["score"] == 94


@pytest.mark.parametrize("a,b", [
    ("量與組合 > −10", "量與組合 < 0"), ("≥0", "≤0"), ("高於1.5%", "低於或等於15%"),
    ("每台不低於2,000美元", "低於2500美元"), ("增速不高於0%", "增速等於0%"),
    ("增幅大於0%", "增幅不等於0%"), ("不等於5", "不等於6"), ("成長", "增加"),
    ("營收上升", "營收持平或上升"), ("至少-5.5%", "不少於−5.50%"),
    ("增幅高於0%", "增幅低於0個百分點"), ("未揭露", "低於0"),
])
def test_overlapping_or_unusable_outcomes(a, b):
    for expected, alternative in ((a, b), (b, a)):
        result = select([row(expected=expected, alternative=alternative)])
        assert not result["selected"] and result["rejected"][0]["reason"]


@pytest.mark.parametrize("a,b", [
    ("大於0", "小於0"), ("不高於0", "高於0"), ("至少５％", "小於5%"),
    ("高於0.50", "不超過0.5"), ("等於0", "不等於零"), ("超過2,000美元", "≤2000美元"),
    ("上升", "持平或下降"), ("出貨持平", "出貨下滑"), ("小於−2", "大於+2"),
    ("升幅高於2個百分點", "升幅至多2pp"), (">100基點", "<=100bps"),
    ("增速高於或等於-0.3%", "增速低於−0.3％"), ("營益率未上升", "營益率上升"),
])
def test_mutually_exclusive_outcomes(a, b):
    result = select([row(expected=a, alternative=b)])
    assert result["selected"][0]["score"] == 100


def test_against_exhaustive_one_dimensional_witnesses():
    ops = {"<": operator.lt, "<=": operator.le, "=": operator.eq,
           ">": operator.gt, ">=": operator.ge, "!=": operator.ne}
    for left, right, x, y in product(ops, ops, (-1, 0, 1), (-1, 0, 1)):
        witness = any(ops[left](i/2, x) and ops[right](i/2, y) for i in range(-4, 5))
        result = select([row(expected=f"{left}{x}", alternative=f"{right}{y}")])
        assert bool(result["rejected"]) == witness, (left, x, right, y)


def test_cosmetic_rewrites_cannot_create_contrast():
    r = row()
    for dest, src in [("rival", "mechanism"), ("counter_question", "question"),
                      ("alternative_update", "update"), ("alternative", "expected")]:
        result = select([{**r, dest: r[src] + "！！。"}])
        assert not result["selected"]
    assert select([row(update=">10%", alternative_update="<10%")])["selected"]


def test_label_and_axis_changes_do_not_create_new_observations():
    a = row("折讓", metric="營業利益率", proxy=True)
    b = row("成本", metric="營益率！", stance="反共識", axis="fixed_cost")
    c = row("損耗", metric="營益率", scope="歐洲", axis="unit_cost")
    result = select([a, b, c])
    assert {q["driver"] for q in result["selected"]} == {"成本", "損耗"}
    assert result["rejected"][0]["question"] == a["question"]
    repeated = row("損耗", metric="營收", question="是否仍在增收？")
    assert len(select([c, repeated])["selected"]) == 1


def test_earlier_better_card_discounts_related_checks():
    a = row("滲透率")
    b = row("流失", effort="medium")
    c = row("每戶單價", axis="price", impact="medium")
    d = row("交叉銷售", driver="滲透率", proxy=True)
    result = select([b, c, d, a])
    assert [x["score"] for x in result["selected"]] == [100, 90, 72, 53]
    assert not result["top_tied"]


def test_tied_rank_and_stable_cutoff_under_shuffles():
    rows = [row("年費", axis="price"), row("續訂數量"), row("升級量"), row("延後入帳", axis="timing", action="wait")]
    originals = deepcopy(rows)
    expected = select(rows, limit=2)
    assert expected["top_tied"] and expected["cutoff_tied"]
    assert {r["rank"] for r in expected["selected"]} == {1}
    assert len({r["axis"] for r in expected["selected"]}) == 2
    assert len(expected["selected"]) == len(expected["rejected"]) == 2
    for order in permutations(rows):
        assert select(order, limit=2) == expected
    assert rows == originals
    single = select(rows, limit=1)
    assert len(single["selected"]) == 1 and single["top_tied"] and single["cutoff_tied"]
    all_rows = select(rows)
    assert [r["rank"] for r in all_rows["selected"]] == [1, 1, 1, 4]
    assert not all_rows["cutoff_tied"]


def test_punctuation_does_not_change_rank_or_membership():
    group = [row("定價", axis="price"), row("流失"), row("擴廠", axis="fixed_cost")]
    def ordering(data):
        return [(r["driver"], r["score"], r["rank"]) for r in select(data, limit=2)["selected"]]
    for field in ("metric", "mechanism", "period", "scope", "question", "expected",
                  "counter_question", "update", "alternative_update"):
        modified = [dict(r, **{field:r[field] + "．！？"}) for r in reversed(group)]
        assert ordering(modified) == ordering(group)
