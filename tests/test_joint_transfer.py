"""Offline cross-checks on transfer. No online inference."""

import hashlib
from math import isclose
from statistics import mean
import pytest

pytest.importorskip("scipy")
from research import (
    joint_forecast as jf,
    joint_distribution as dist,
    joint_diagnostics as diag,
)
from research import joint_transfer as tr, joint_transfer_score as scorer
from research.statement_evaluation import read
from research import identification as spec


def test_center_width_swap():
    shifts = {k: dict(p10=-2, p50=0.4, p90=3) for k in jf.LINES}
    for k, quant in diag.ablate(shifts, True, False).items():
        assert quant["p50"] == 0.4
        assert isclose(quant["p90"] - 0.4, 5 * dist.Z90)
        assert isclose(quant["p10"] - 0.4, -5 * dist.Z90)
    assert diag.ablate(shifts, False, True)["A"] == {"p10": -2.4, "p50": 0, "p90": 2.6}


def test_interval_score():
    assert diag.interval_score(-1, 1, 0) == 2
    assert diag.interval_score(-1, 1, -1.5) == 7
    assert diag.interval_score(-1, 1, 1.5) == 7
    with pytest.raises(ValueError):
        diag.interval_score(1, -1, 0)


def test_disjoint_issuers_and_prompts():
    assert not set(tr.ISSUERS) & {c.issuer for c in spec.cases(jf.INPUT)}
    plan = read(tr.ROOT / "plan.json")
    for m in tr.SCHEMA:
        assert plan["prompts"][m] == jf.PROMPTS[m]
    assert "outcomes" not in plan
    for c in spec.cases(tr.INPUT):
        assert 0 < min(spec.split(c.q2_last)) and c.prior_by <= c.cutoff


@pytest.mark.parametrize(
    "root,labels,n", [(tr.ROOT, scorer.LABELS, 16), (jf.ROOT, scorer.score.ACTUAL, 21)]
)
def test_recompute_rps_and_labels(root, labels, n):
    assert len(list((root / "calls").glob("*.json"))) == n
    summary = read(root / "summary.json")
    assert hashlib.sha256(labels.read_bytes()).hexdigest() == summary["labels"]
    raw = read(root / "scores.json")["rows"]
    for method, stats in summary["methods"].items():
        rows = [r for r in raw if r["method"] == method]
        assert (
            len(rows) == stats["n"]
            and len(set(r["issuer"] for r in rows)) == stats["n"]
        )
        scores = [
            (
                (r["below"] - (r["actual"] == "bear")) ** 2
                + (r["above"] - (r["actual"] == "bull")) ** 2
            )
            / 2
            for r in rows
        ]
        assert stats["rps"] == pytest.approx(mean(scores))
        if "first_hit" in stats:
            assert stats["joint_credit"] <= stats["first_hit"] <= stats["any_hit"]
            assert stats["joint_credit"] <= stats["top_credit"]
            assert stats.get("joint_amount", 0) <= stats["joint_credit"]
    assert (
        dist.digest(read(root / "predictions.json")) == summary["seal"]["predictions"]
    )
    assert dist.digest(read(root / "answers.json")) == summary["seal"]["answers"]


def test_analytic_zero_is_tied():
    from research.joint_analytic import gaussian

    for c in spec.cases(tr.INPUT):
        mu, sigma, bound, p = gaussian(c, None)
        assert mu == 0 and p[0] == p[2] and p[0] > p[1]
        assert 0 < sigma <= 5 and bound < 1e-60
        assert sum(p) == pytest.approx(1.0)


def test_analytical_matches_simulation_probabilities():
    results = read(tr.ROOT / "analytic.json")
    assert results["max_prob_error"] < 0.002
    assert results["max_floor_probability_bound"] < 1e-60
    assert set(results["true_ties"]) == {"TSLA", "PG", "META", "MSFT"}
    assert results["methods"]["exact"]["top_credit"] == 6
    assert read(tr.ROOT / "summary.json")["methods"]["fixed_width"]["top_credit"] == 4
