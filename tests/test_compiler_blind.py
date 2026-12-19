"""Frozen scores, counterexamples, and Chinese quantity boundaries."""

from copy import deepcopy
from fractions import Fraction

import pytest

from research.hypogen2.compiler.replay import report
from research.hypogen2.compiler_blind import audit, design, probes, score
from research.hypogen2.compiler_blind.design import HERE, read
from research_app import mechanism_compiler as mc
from research_app import mechanism_math as mm
from research_app.earnings import EarningsError
from research_app.enrichment import numbers


def sample_case():
    view = dict(read(HERE / "packets.json")["open"]["items"][1])
    assert view.pop("id") == "E02"
    return view, read(HERE / "answers.json")["E02"]


@pytest.mark.parametrize(
    "term",
    [
        "零件漲價",
        "進口零件價格",
        "汽車零件成本",
        "電子零件供應",
        "更換零件單價",
        "零件廠",
    ],
)
def test_component_terms_are_not_evidence_for_a_count(term):
    assert numbers(term) == set()
    assert numbers(term + "提高１２元，出貨五件") == {"12元", "五件"}
    assert numbers("出貨為零件") - numbers(term) == {"零件"}


@pytest.mark.parametrize(
    ("phrase", "expected"),
    [
        ("交付零件。", "零件"),
        ("交付量為零件", "零件"),
        ("合計零件庫存", "零件"),
        ("庫存降至零件", "零件"),
        ("交付量：零件漲價", "零件"),
        ("存貨為零件，零件短缺", "零件"),
        ("零件價格漲三元", "三元"),
        ("零元", "零元"),
        ("0件", "0件"),
        ("五十件", "五十件"),
        ("零件成本下降8%", "8%"),
        ("零件廠只售出１件", "1件"),
        ("零件漲價，交付量為零件", "零件"),
    ],
)
def test_narrow_noun_exception_preserves_amounts(phrase, expected):
    assert numbers(phrase) == {expected}


@pytest.mark.parametrize(
    "bad", ["零件漲價5元", "零件漲價十倍", "理賠量降至零件", "售出0件", "三件報廢"]
)
def test_unstated_quantity_still_rejected(bad):
    view, answer = sample_case()
    answer["proposal"]["upper_mechanism"] = bad
    assert not score.submit(view, answer)["ready"]


def test_blind_draw_one_bit_change_assignment_and_presentation():
    draw = design.problems(read(HERE / "draw.json")["seed"])
    assert read(HERE / "packets.json") == {
        p: design.forms(draw, p) for p in ("open", "rank")
    }
    blocks = {}
    for view, key in draw.values():
        role = key["role"]
        blocks.setdefault(key["family"], {})[role] = tuple(key["flags"])
        assert set(view) == (
            {"issuer", "period", "event"} | ({"options"} if role != "open" else set())
        )
        if role != "open":
            assert set(view["options"]) == {"K1", "K2", "K3", "K4"}
    assert len(blocks) == 12
    for group in blocks.values():
        assert len(set(group.values())) == 3
        assert (
            sum(
                a != b
                for a, b in zip(group["diagnostic"], group["control"], strict=True)
            )
            == 1
        )


def test_lock_replay_and_only_original_rejection_changes():
    first = read(HERE / "original_results.json")
    now = score.run()
    assert now == read(HERE / "results.json")
    assert first["ranking"] == now["ranking"]
    assert first["summary"]["open"] == {
        "n": 12,
        "compiled": 11,
        "correct": 11,
        "equal_invoices": 5500,
    }
    assert now["summary"]["open"] == {
        "n": 12,
        "compiled": 12,
        "correct": 12,
        "equal_invoices": 6000,
    }
    assert [i for i, x in now["generation"].items() if x != first["generation"][i]] == [
        "E02"
    ]
    assert now["summary"]["all"] == {
        "n": 24,
        "before": 24,
        "after": 24,
        "fixed": 0,
        "spoiled": 0,
        "switched": 0,
    }
    assert now["summary"]["paired"]["effect_percentage_points"] == 0
    for row in now["ranking"].values():
        assert row["distinct"] in ([3, 4] if row["arm"] == "diagnostic" else [1])
        assert row["invoice_if_truthful"]["two"] == "1"


def test_witness_and_menu_are_independent_of_candidate_order():
    draw = design.problems(read(HERE / "draw.json")["seed"])
    view, key = draw["R13"]
    direct = design.sample(view, key)
    reverse = probes.probe(key["fields"], "元", dict(reversed(view["options"].items())))
    assert direct == reverse
    assert direct["split"] == 5 and direct["joint_split"] == 6
    assert len(direct["diagnostic"]["rows"]) == len(direct["control"]["rows"])
    assert set(direct["diagnostic"]) == {"columns", "rows", "values"}


def test_sample_does_not_read_solution_or_allocation():
    view, key = design.problems("independent")["R01"]
    expected = design.sample(view, key)
    assert (
        design.sample({"options": view["options"]}, {"fields": key["fields"]})
        == expected
    )


def test_mismatched_units_and_invalid_divisors():
    fields = {"A": ["金額", "元"], "B": ["容量", "件"]}
    with pytest.raises(ValueError, match="incomparable"):
        probes.probe(fields, "元", {"a": "SUM(A)", "b": "SUM(B)"})
    with pytest.raises(ValueError, match="feasible"):
        probes.probe(fields, "比值", {"a": "SUM(A)/SUM(A-A)", "b": "SUM(B)/SUM(B)"})


def test_missed_case_cannot_receive_partial_credit():
    draw = design.problems(read(HERE / "draw.json")["seed"])
    view, key = draw["E02"]
    answer = read(HERE / "answers.json")["E02"]
    p = answer["proposal"]
    p["formula"], p["proxy"] = p["proxy"], p["formula"]
    result = score.grade_open(view, key, answer)
    assert result["compiled"] and not result["hit"]
    assert 0 < result["equal"] < 500 and "failure" in result
    assert not score.grade_open(view, key, {"proposal": None, "gap": "棄答"})["hit"]


def test_paired_changes_and_two_sided_enumeration():
    rows = [
        {"family": family, "arm": arm, "pre": 0, "post": int(arm == "diagnostic")}
        for family in range(3)
        for arm in ("control", "diagnostic")
    ]
    assert score.paired(rows) == {
        "blocks": 3,
        "effect_percentage_points": 100,
        "sign_flip_two_sided": 0.25,
    }


def test_exchange_witness_replays_and_preserves_each_column():
    item = audit.exchange_case()
    assert item == read(HERE / "audit.json")["exchange_case"]
    witness = item["after"]
    assert item["before"]["tested"] == 358 and witness["tested"] == 364
    assert witness["exchanged"] == "A" and item["delta"] == "-1"
    a, b = (witness[side]["rows"] for side in ("baseline", "current"))
    assert len(a) == len(b) == 2
    for k in a[0]:
        assert sorted(r[k] for r in a) == sorted(r[k] for r in b)
        assert (a[0][k] != b[0][k]) == (k == "A")


def test_replay_version_and_reject_altered_exchange():
    view, answer = sample_case()
    r = report(view)
    pool = score.submit(view, answer)
    assert pool["compiler"]["version"] == 2
    # Construct a valid v1 unresolved record, with no novel quantities in it.
    draft = mc.Program.model_validate(
        answer["proposal"] | {"upper_mechanism": "工料漲價"}
    )
    _, old = mc._compile(r, draft, exchange=False)
    legacy = pool | old
    assert legacy["compiler"]["version"] == 1
    assert legacy["compiler"]["stress"]["status"] == "unresolved"
    assert mc.verify(r, legacy)
    for version in (1, True, 3, 2.0, None):
        altered = deepcopy(pool)
        altered["compiler"]["version"] = version
        with pytest.raises(EarningsError):
            mc.verify(r, altered)
    altered = deepcopy(pool)
    altered["compiler"]["stress"]["exchanged"] = "B"
    with pytest.raises(EarningsError):
        mc.verify(r, altered)


@pytest.mark.parametrize("op", ["le", "requires"])
def test_swap_rechecks_feasibility_and_holds_parameters_fixed(op):
    inputs = list(probes.columns({"A": ["單價", "元"], "B": ["扣款", "元"]}).values())
    inputs += [
        mm.Input(symbol="C", label="費用", kind="shared", unit="元", quote="費用"),
        mm.Input(symbol="D", label="上限", kind="literal", unit="元", quote="上限"),
    ]
    p = mm.Compiled(
        inputs,
        [mm.Constraint(left="A", op=op, right="B")],
        "SUM(MIN(A,B))+C+D",
        "MIN(SUM(A),SUM(B))+C+D",
        {"D": Fraction(8)},
    )
    seen = {}
    test = mm._exchange(p, seen, 0)
    assert seen and test["tested"] == len(seen)
    for rows, _, _ in seen.values():
        assert all(p.feasible(r) and r["C"] == 2 and r["D"] == 8 for r in rows)
    assert mm._exchange(p, dict.fromkeys(range(1024)), 500)["tested"] == 500


def test_repeat_candidates_are_not_proof_of_uniqueness():
    test = probes.probe(
        {"A": ["金額", "元"], "B": ["費用", "元"]},
        "元",
        {"a": "SUM(A+B)", "b": "SUM(B+A)"},
    )
    assert test["split"] == test["joint_split"] == 0 and test["followup"] is None


def test_archived_tokenizer_is_local_and_resets_after_error():
    from contextvars import Context

    from research_app.enrichment import archived_literal_counts

    with pytest.raises(RuntimeError, match="interrupted"), archived_literal_counts():
        assert numbers("零件缺貨") == {"零件"}
        assert not Context().run(numbers, "零件缺貨")
        raise RuntimeError("interrupted")
    assert not numbers("零件缺貨")


def test_previous_receipt_still_replays_current_product_recovers_components():
    from research.hypogen2.quantities.replay import generate, old_focus
    from research_app.enrichment import archived_literal_counts

    _, event, raw, _, reference = next(x for x in old_focus() if x[0] == "49a")
    assert not reference["valid"]
    with archived_literal_counts():
        assert not generate(event, raw, False, True)["ready"]
    assert generate(event, raw, False, True)["ready"]
