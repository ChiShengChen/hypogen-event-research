"""Verify point-in-time inputs, receipts and independently solve the public hypotheses."""

from decimal import Decimal
import math
import csv
import pytest
from research import sector_forecast as g, sector_sets as s, sector_evaluation as e
from research.sector_binary import masks
from research.sector_local import numerical
from research.statement_evaluation import read


@pytest.mark.parametrize("q", [2, 3])
def test_only_prior_files_open(monkeypatch, q):
    opened = []
    orig = g.source

    def spy(y, k):
        opened.append((y, k))
        assert y < 2025 or k < q
        return orig(y, k)

    monkeypatch.setattr(g, "source", spy)
    answers = g.freeze(q)
    assert len(answers) == 128 and len(numerical(q)) == 16
    assert set(opened) == {(2024, q), (2025, q - 1)}
    plan = read(g.ROOT / f"q{q}" / "plan.json")
    for name, data in g.cases(q).items():
        assert name not in data
        assert data == plan["cases"][name]
        assert data["anchor"]["R"] == pytest.approx(
            data["prior"]["R"] * data["last"]["R"] / data["p"]["R"], abs=1e-6
        )
        for k in ("p", "last", "prior", "anchor"):
            a = data[k]
            assert a["R"] - a["C"] - a["E"] == pytest.approx(a["O"], abs=2e-6)


def test_reject_wrong_receipt(monkeypatch):
    fetch = g.ev.Store.read

    def bad(self, key):
        ans = fetch(self, key)
        if key.startswith("calls/"):
            ans["prompt_sha256"] = "broken"
        return ans

    monkeypatch.setattr(g.ev.Store, "read", bad)
    with pytest.raises(ValueError, match="mismatched replay"):
        g.freeze(2)


def test_thresholds_and_penalty():
    v = dict(R=100, C=70, E=20, O=10)
    x = dict(anchor=v, prior=v, sector="test")

    def call(y, fc):
        return e.score(2, "A", x, y, "m", "a", fc)

    edge = call(dict(v, R=104, O=13), dict(v, R=101, O=11))
    assert edge["loss"] == 2.5 and edge["joint"] == 0
    assert e.zone(1) == e.zone(-1) == 0
    assert call(dict(v, R=105, O=14), dict(v, R=102, O=12))["joint"] == 1
    assert call(v, dict(v, R=0))["loss"] == 100
    assert call(v, dict(v, C=-1))["valid"] == 0
    assert call(v, dict(v, O=-2))["valid"] == 1
    assert call(v, v)["R_brier"] is None
    assert e.driver(dict(v, C=80, O=0), v) == "C-"
    assert e.driver(dict(v, E=50, O=-20), v) == "E-"


@pytest.mark.parametrize("m", [0, 1, 5, 100, -100])
def test_fixed_scale(m):
    assert e.up(m) + e.up(-m) == pytest.approx(1)
    assert 0 <= e.up(m) <= 1
    assert e.up(0) == 0.5


def independent(task):
    d = lambda x: Decimal(str(x))
    result = ""
    for row in task["candidates"]:
        q, p, v, f = [d(row[k]) for k in ("Q", "P", "v", "F")]

        def cost(n):
            return v * n + f + d(task["lambda"]) * max(n - 100, 0) ** 2 / 100

        assert abs(p * q - 100) < d(0.00001)
        assert abs(p * q - cost(q) - d(task["E"]) - d(task["O"])) < d(0.00001)
        assert min(v, p, f, q) > 0
        values = dict(X=cost(q + 10) - cost(q), Y=d(0.96) * p * (q + 8))
        result += (
            "1"
            if all(d(a) <= values[k] <= d(b) for k, (a, b) in task["ranges"].items())
            else "0"
        )
    return result


def test_independent_decimal_oracle():
    worlds = s.panel()
    assert len(worlds) == 16
    for tasks, i in worlds:
        keep = {}
        for k, t in tasks.items():
            assert s.solve(t) == independent(t)
            keep[k] = e.indices(independent(t))
            assert i in keep[k]
        assert keep["fine"] == {i} and keep["noise"] == keep["coarse"]
        assert keep["fine"] < keep["coarse"] < keep["missing"] < set(range(6))
        assert any(s.solve(t) != s.solve(t, True) for t in tasks.values())


def test_empty_and_wrong_singleton_are_distinct():
    def sc(mask):
        return e.set_score(0, "coarse", "A", "a", "100010", mask, 0)

    assert sc("000000")["empty"] == 1 and sc("000000")["false_singleton"] == 0
    assert sc("100000")["truth_covered"] and sc("100000")["false_singleton"]
    assert sc("111111")["all_covered"] and not sc("111111")["exact"]
    assert sc("111111")["jaccard"] == pytest.approx(1 / 3)
    with pytest.raises(ValueError):
        sc("10X010")


def test_sets_replay():
    assert len(s.freeze()) == 128
    assert len(masks()) == 128
    assert len(s.local_texts()) == 128


def test_cluster_unit_and_scores():
    data = e.forecast_rows(2) + e.forecast_rows(3)
    assert len(e.groups(data, "ticker")) == 16
    assert len(e.groups(data, "q", "ticker")) == 32
    assert len(data) == 640
    for r in data:
        assert math.isfinite(r["loss"])
        assert r["joint_driver"] <= r["joint"] <= r["directions"]
        if r["valid"]:
            assert sum(r["O_p_" + k] for k in ["flat", "up", "down"]) == pytest.approx(
                1
            )
    stats = read(g.ROOT / "statistics.json")
    delta = e.difference(data, "loss", "economic", "direct")
    assert stats["primary"]["delta"] == pytest.approx(delta)
    with (g.ROOT / "forecasts.csv").open() as f:
        assert len(list(csv.DictReader(f))) == len(data)
    with (s.DIR / "masks.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 896
    assert all(len(x["answer"]) == 6 for x in rows)


def test_query_cost_integrates_over_possible_truths():
    from research import sector_query as q

    assert q.utility([1, 1, 1, 1, 1, 1]) == (6, 0)
    assert q.utility([1, 2, 3, 4, 5, 6]) == (1, 1)
    assert q.utility([1, 1, 2, 3, 4, 5]) == pytest.approx((8 / 6, 4 / 6))
    for readings, fields in q.items():
        assert set(fields.values()) == set("XYQF")
        for seq in readings.values():
            survivors = [sum(x == y for x in seq) for y in seq]
            assert q.utility(seq)[0] == pytest.approx(sum(survivors) / 6)
    assert len(q.freeze()) == 32


def test_cohort_and_available_dates():
    for q in [2, 3]:
        prev = g.source(2025, q - 1)
        prior = g.source(2024, q)
        result = g.source(2025, q)
        assert len(result) == 16
        for p, b, y in zip(prev, prior, result, strict=True):
            assert b["filed"] < p["filed"] < y["period"] < y["filed"]
            for key in ("R", "C", "O"):
                delta = y["comparative"][key] - b["values"][key]
                assert delta == pytest.approx(
                    27 if y["ticker"] == "TGT" and key == "C" else 0
                )
