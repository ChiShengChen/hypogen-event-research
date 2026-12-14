import csv
from dataclasses import replace
from datetime import date
from itertools import product

import numpy as np
import pytest
from research import historical_covariance as hc, historical_decomposition as audit
from research import joint_analytic
from research.statement_evaluation import read


@pytest.fixture(scope="module")
def observed():
    return hc.observations(read(hc.HISTORY))


@pytest.fixture(scope="module")
def replay(observed):
    return hc.forecasts(observed)


def test_filing_coverage_and_changes(observed):
    records = read(hc.HISTORY)
    assert len(records) == 75 and len(observed) == 71
    assert len(set(r["url"] for r in records)) == 75
    assert {(r.issuer, r.fy) for r in observed if r.regime == r.fy and r.fy > 2022} == {
        ("MSFT", 2023),
        ("MSFT", 2025),
        ("KO", 2025),
        ("IBM", 2024),
    }
    nv = next(r for r in observed if r.key == "NVDA-2025")
    assert np.allclose(nv.components[2], [22563, 2647, 834])
    assert nv.x[0] == pytest.approx(100 * (26272 / 10323 - 22563 / 4284))
    for row in observed:
        q, l, q1, p = row.components
        assert row.weights @ row.x == pytest.approx(
            100 * (q.sum() - (l * q1 / p).sum()) / l.sum()
        )


def test_detect_invalid_filing():
    good = next(r for r in read(hc.HISTORY) if r.get("A"))
    with pytest.raises(ValueError, match="duplicate"):
        hc.observations([good, good])
    for broken in [
        dict(A=good["T"]),
        dict(filed=good["period"]),
        dict(A=[1, 2, 3]),
        dict(T=[np.nan] * 4),
    ]:
        with pytest.raises(ValueError):
            hc.observations([good | broken])


def test_estimator():
    x = np.array([[3.0, -1.0, 2.0], [1.0, -1.0, 0.0]])
    expected = (x.T @ x + 2 * 4 * np.eye(3)) / 4
    np.testing.assert_allclose(hc.estimate(x, 2), expected)
    assert expected[0, 1] < 0 and min(np.linalg.eigvalsh(expected)) > 0
    np.testing.assert_allclose(hc.estimate([], 2), 4 * np.eye(3))
    with pytest.raises(ValueError):
        hc.estimate(x, 0)


def test_no_future_or_heldout_rows(observed):
    cutoff = date(2024, 1, 5)
    args = ("NVDA", 2024, cutoff, 2021)
    own, peers = hc.training(observed, *args)
    extraneous = [
        replace(own[0], fy=2024, filed=cutoff),
        replace(peers[0], fy=2023, filed=date(2024, 1, 6)),
    ]
    before = hc.fit(own, peers)[1]
    after = hc.fit(*hc.training(observed + extraneous, *args))[1]
    assert before == after
    assert all(r.issuer != "NVDA" for r in peers)
    assert all(r.filed <= cutoff and r.fy < 2024 for r in own + peers)


def test_frozen_controls(replay):
    answers = read(hc.jt.ROOT / "answers.json")
    for c in hc.sp.cases(hc.jt.INPUT):
        s = c.issuer
        law = replay[f"{s}-2026"]["predictions"]["fixed"]
        center, sd, _, p = joint_analytic.gaussian(c, answers[s]["numeric"]["shift"])
        np.testing.assert_allclose(law["probs"], p, atol=1e-13, rtol=0)
        assert law["sd"] == pytest.approx(sd)
        assert law["center"] == pytest.approx(center)
        if center == 0:
            assert law["probs"][0] == law["probs"][2]
    original = list(
        csv.DictReader((hc.jt.ROOT / "analytic.csv").read_text().splitlines())
    )
    for r in original:
        if r["method"] != "exact":
            continue
        p = replay[r["issuer"] + "-2026"]["predictions"]["fixed"]["probs"]
        assert hc.score.score_prob(p, r["actual"])["rps"] == pytest.approx(
            float(r["rps"]), abs=1e-12
        )


def test_temporal_joins_and_covariance(observed, replay):
    by_key = {r.key: r for r in observed}
    assert len(replay) == 50
    for k, run in replay.items():
        info = run["fit"]
        assert set(info["own"]).isdisjoint(info["peers"])
        if run["panel"] == "rolling":
            assert info["n"] >= 2
        for key in info["peers"] + info["own"]:
            h = by_key[key]
            assert key != k and h.fy < run["fy"] and str(h.filed) <= run["cutoff"]
            assert (h.issuer == run["issuer"]) == (key in info["own"])
        assert np.linalg.eigvalsh(info["matrix"]).min() > 0
        for v in run["predictions"].values():
            mass = np.array(v["table"])
            assert mass.shape == (3, 9) and mass.min() >= 0
            assert mass.sum() == pytest.approx(1)
            assert np.allclose(mass.sum(axis=1), v["bounded"])
            assert sum(v["probs"]) == pytest.approx(1)
            assert v["lo"] <= v["hi"]


def test_singular_covariance_and_floors():
    w = np.array([0.3, 0.5, 0.2])
    m = np.zeros(3)
    covariance = hc.estimate([[150.0, 0, 0]], 5, 0)
    law = hc.physical(w, m, covariance, np.full(3, -100.0))
    assert 0.2 < law["clipped_mass"] < 0.3
    assert law["bounds"][0] >= -30
    assert hc.gaussian(w, m, np.zeros((3, 3)))["probs"] == [0, 1, 0]


def test_replay_and_posthoc(observed, replay):
    rows = hc.scores(replay, observed)
    summary = hc.aggregate(rows)
    assert summary == read(hc.ROOT / "summary.json")
    assert [
        summary[k]["methods"]["history"]["n"]
        for k in ("transfer", "development", "rolling", "inside", "outside")
    ] == [8, 7, 35, 4, 31]
    assert summary["rolling"]["contrasts"]["rps"]["issuers"] == 13
    diagnostics = audit.diagnostics(replay, rows, observed)
    assert audit.summarize(diagnostics) == read(hc.ROOT / "decomposition.json")
    for row in diagnostics:
        assert row["rps"] == pytest.approx(row["base_loss"] + row["direction_loss"])


def test_direction_invariant_to_rebasing():
    for prob, stance in product(([0.4, 0.4, 0.2], [0.5, 0, 0.5], [0, 1, 0]), hc.jf.S):
        a = audit.parts(prob, stance)
        b = audit.parts(audit.rebase(prob, 0.2), stance)
        if prob[1] < 1:
            assert a["brier"] == pytest.approx(b["brier"])
        if stance == "base" or prob[1] == 1:
            assert a["brier"] is None
