"""Numerical and integrity tests of the FY26 follow-up, no network or model calls."""

import copy
import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")
from research import (
    joint_distribution as dist,
    joint_forecast as jf,
    joint_settlement as post,
)
from research import identification as sp
from research.statement_evaluation import read


@pytest.fixture
def case():
    return sp.cases(jf.INPUT)[0]


def test_prior_symmetry_and_normalization(case):
    v = dist.distribution(case)
    assert v["total"][0] == v["total"][2]
    a = np.array(v["table"])
    assert a.shape == (3, 9) and a.sum() == 1 and a.min() >= 0
    assert np.array_equal(a.sum(axis=1), v["total"])
    assert post.score_prob(v["total"], "bull")["top_credit"] == 0.5


def test_boundaries():
    for b in (0.25, 1.0):
        assert list(dist.buckets(np.array([-b - 0.001, -b, 0, b, b + 0.001]), b)) == [
            0,
            1,
            1,
            1,
            2,
        ]
    assert post.score_prob([0.0, 1.0, 0.0], "base")["rps"] == 0
    assert post.score_prob([0.0, 0.0, 1.0], "bear")["rps"] == 1
    with pytest.raises(ValueError):
        post.score_prob([0.5, 0.51, 0], "bear")


def test_invalid_quantiles_on_one_line(case):
    x = {k: dict(p10=-3, p50=1, p90=2) for k in jf.LINES}
    x["B"]["p10"] = 1
    assert dist.distribution(case, x)["fallback"] == ["B"]
    with pytest.raises(ValueError):
        dist.distribution(case, x, -0.2)


def test_scale_invariance(case):
    bigger = case.model_copy(
        update={
            k: tuple(10 * a for a in getattr(case, k))
            for k in ("q1", "q1_last", "q2_last")
        }
    )
    assert dist.distribution(case)["table"] == dist.distribution(bigger)["table"]


def test_missing_and_duplicate():
    with pytest.raises(ValueError):
        post.settle(sp.cases(jf.INPUT), [read(post.ACTUAL)[0]] * 2)
    assert {o["status"] for o in post.settle(sp.cases(jf.INPUT), []).values()} == {
        "pending"
    }


def test_interval_check_is_not_just_direction(case):
    a, b, r = (float(x) for x in case.reference())
    o = dict(A=a + 500, B=b + 500, total=a + b + r + 1000)
    p = {
        "amounts": dict(
            A=dict(lo=450, hi=550), B=dict(lo=450, hi=550), other=dict(lo=5, hi=10)
        )
    }
    assert post.amounts(case, o, p) == (True, False)
    p["amounts"]["A"]["lo"] = 510
    assert post.amounts(case, o, p) == (False, False)


def test_ranking_keeps_missing_mass_and_ties(case):
    p = dict(
        A="up",
        B="up",
        focus="A",
        quote=case.notes["A"],
        condition="門檻",
        mechanism="換機回流",
        overturn="支出",
        confound="量價",
    )
    q = copy.deepcopy(p)
    q.update(focus="B", quote=case.notes["B"], mechanism="服務付費")
    ans = {"bull": {"paths": [p, q]}}
    law = dist.distribution(case)
    info = dist.candidates(case, ans, "bull", law)
    assert info["rerank"] == 1 and not info["structural"]
    assert info["outside_conditional"] == pytest.approx(
        1 - law["table"][2][8] / law["total"][2]
    )
    p.update(quote="虛構的引述不能通過")
    assert dist.candidates(case, ans, "bull", law)["rerank"] == 2
    ans["bull"]["paths"] = []
    info = dist.candidates(case, ans, "bull", law)
    assert info["outside_conditional"] == 1 and info["rerank"] is None


def test_frozen_predictions_are_pre_outcome():
    pred = read(jf.ROOT / "predictions.json")
    assert dist.digest(pred) == read(jf.ROOT / "forecast_seal.json")["predictions"]
    for k, issuer in pred.items():
        for m, t in issuer["methods"].items():
            assert sum(t["probs"]) == pytest.approx(1)
            assert all(st.get("pick") in (None, 1, 2) for st in t["states"].values())
        for x, y in [
            ("contrast", "contrast_rank"),
            ("numeric_native", "numeric_rank"),
            ("numeric_unranked", "numeric_joint"),
        ]:
            assert issuer["methods"][x]["probs"] == issuer["methods"][y]["probs"]
