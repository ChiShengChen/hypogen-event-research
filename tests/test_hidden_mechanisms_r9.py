"""Test inference against independently simulated outcomes, including the unidentifiable stratum."""

from collections import Counter, defaultdict
from itertools import permutations

import pytest

from research.hypogen2.reasoning_r2.sources import put, read
from research.hypogen2.reasoning_r6.pipeline import receipt
from research.hypogen2.reasoning_r9 import (
    challenge,
    evaluation,
    extension,
    historical,
    packets,
    pipeline,
    review,
)
from research.hypogen2.reasoning_r9.__main__ import solve
from research.hypogen2.reasoning_r9.worlds import REGIMES, make
from research_app import channel_inference as c
from research_app import mechanism_distribution as m


@pytest.mark.parametrize("seed", [0, 31, 98, 713])
def test_twins_are_matched_and_isolated(seed):
    public, hidden = make(seed)
    assert (public, hidden) == make(seed)
    groups = defaultdict(list)
    for k, h in hidden.items():
        groups[h["block"]].append(k)
    assert len(groups) == 24
    assert Counter(x["regime"] for x in hidden.values()) == dict.fromkeys(REGIMES, 12)
    for a, b in groups.values():
        assert a in packets.batchkeys(0) and b in packets.batchkeys(1)
        x, y = hidden[a], hidden[b]
        assert public[a] == public[b] and x["leader"] != y["leader"]
        assert x["shock"] == y["shock"]
        assert (x["replies"] == y["replies"]) == (x["regime"] == "blackout")
        assert sum(x["weights"]) == 10 and sorted(x["weights"]) == public[a]["bag"]
        assert x["removed"] - x["actual"] == x["delta"]
        assert x["removed"] == m.project(x["weights"], public[a], "F") + x["shock"]


@pytest.mark.parametrize("seed", [5, 211])
def test_expected_reduction_is_nonnegative(seed):
    public, hidden = make(seed)
    for k, b in public.items():
        plan = m.plan_query(b)
        assert 0 <= min(plan["gain"]) <= max(plan["gain"]) <= 0.5
        prior = m.infer(b)
        assert prior["action"] == "defer"
        assert sorted(prior["probabilities"]) == [0, 0, 0.5, 0.5]
        for j, y in enumerate(hidden[k]["replies"]):
            r = m.infer(b, (j, y))
            assert sum(r["probabilities"]) == pytest.approx(1)
            assert r["probabilities"][m.AXES.index(hidden[k]["leader"])] > 0
            assert sorted(r["q"]) == r["q"]
        if hidden[k]["regime"] == "blackout":
            assert max(plan["gain"]) == 0
        if hidden[k]["regime"] == "audit":
            assert max(plan["gain"]) == 0.5


def example():
    return make(18)[0]["S01"]


def test_scope_and_dependent_origins():
    a = {"origin": "a", "mask": "P", "scope": "gross", "returns": 2, "reading": 5}
    b = {**a, "origin": "b", "reading": 10, "scope": "prior"}
    assert m.reconcile([a, b, a]) == (
        [("P", 3)],
        [["a", "deduct returns"], ["b", "exclude prior"], ["a", "repeat"]],
    )
    with pytest.raises(ValueError, match="independent"):
        m.reconcile([a, {**b, "scope": "net"}])
    with pytest.raises(ValueError, match="one origin"):
        m.reconcile([a, {**a, "returns": 1}])


@pytest.mark.parametrize("bag", [[1, 1, 2, 6], [-1, 1, 3, 7], [0, 1, 3, 5], [1, 9]])
def test_invalid_bags(bag):
    with pytest.raises(ValueError):
        m.candidates({**example(), "bag": bag})


@pytest.mark.parametrize("obs", [(-1, 1), (True, 2), (1, True), (3, 1), (2, 100)])
def test_bad_reading(obs):
    with pytest.raises(ValueError):
        m.infer(example(), obs)


@pytest.mark.parametrize("mask", ["", "Q", "DD"])
def test_no_double_count(mask):
    with pytest.raises(ValueError):
        m.total([1, 2, 3, 4], mask)


def test_inference_sees_only_public_state():
    b = example()
    assert m.plan_query({**b, "leader": "Q", "actual": 999}) == m.plan_query(b)
    assert m.infer(b) == m.infer({**b, "removed": 888, "replies": [0, 0, 0]})
    assert m.infer(b, cross=False) == m.infer({**b, "reports": []})
    assert len(m.candidates(b, cross=False)) >= len(m.candidates(b))
    p = packets.synthetic("S01", b, False, (1, 3))
    assert p == {"id": "S01", "j": 2, "y": 3}
    assert not (
        {"leader", "weights", "actual", "replies", "regime", "block", "shock"}
        & packets.synthetic("S01", b, True).keys()
    )


def test_decision_rule_and_cli():
    b = example()
    plan = solve(b)
    assert plan["test"] == plan["gain"].index(max(plan["gain"])) + 1
    with pytest.raises(ValueError):
        solve(b, 1)


def test_measurement_information():
    worlds = list(permutations([1, 2, 3, 4]))
    assert m.query_value(worlds, ("DPFM", 1)) == pytest.approx(0, abs=1e-10)
    assert m.query_value(worlds, ("P", 1)) > m.query_value(worlds, ("P", 0.5))
    assert sum(
        m.likelihood(worlds[0], ("D", 0.6), v) for v in range(-1, 12)
    ) == pytest.approx(1)


def test_scores_and_missing():
    h = {"leader": "M", "actual": 9, "delta": 2}
    assert evaluation.diagnose(h) == {"brier": 2.0, "hit": 0, "act": 0}
    result = evaluation.diagnose(h, [0.25] * 4, [2, 5, 8], 3)
    assert (
        result["brier"] == 0.75
        and result["cf_mae"] == 1
        and result["interval_score"] == 16
    )
    assert evaluation.diagnose(h, [0.3, 0, 0, 0.7], [2, 5, 8], 3)["act"]
    assert evaluation.forecast(None, [0, 1, 2]) == {}
    with pytest.raises(ValueError):
        evaluation.diagnose(h, [0.3] * 4)
    with pytest.raises(ValueError):
        m.interval_score(7, [3, 1, 2])
    assert m.discrete_quantile([(8, 0.5), (2, 0.5)], 0.5) == 2


def test_paired_bootstrap_keeps_whole_blocks():
    rows = [
        {"block": i // 2, "direct": {"x": v}, "assisted": {"x": 0}}
        for i, v in enumerate([0, 2, -2, 2, 3, None])
    ]
    assert evaluation.paired(rows, "x")["interval"] == [0, 1]
    assert evaluation.paired(rows, "x")["mean"] == 0.5


def test_all_eight_combinations():
    result = evaluation.grid([13])
    assert len(result) == 10
    assert result["no_query"]["brier"] == 0.5
    assert result["oracle"]["cf_mae"] == result["oracle"]["brier"] == 0
    assert result["111"]["act"] < 1 and result["101"]["act"] == 1
    assert all(r["n"] == 48 for r in result.values())


@pytest.mark.parametrize("seed", [0, 1, 3, 21, 8105])
def test_conflicting_current_reports(seed):
    public, hidden = extension.make(seed)
    assert len(public) == len(hidden) == 24
    for k, b in public.items():
        h = hidden[k]
        feasible = c.feasible(b)
        assert 5 <= len(feasible) <= 12
        assert (h["h"], h["s"]) in feasible
        assert len(c.reconcile(b)) == 4
        assert len({(field, value) for field, value, _ in c.reconcile(b)}) == 4
        assert sum(p for _, _, p in c.posterior(b)) == pytest.approx(1)
        repeated = {**b, "reports": b["reports"] * 3}
        assert c.posterior(b) == c.posterior(repeated)
        assert c.account(b, h["h"], h["s"])["q2"] == h["q2"]
        assert c.account(b, h["h"], h["s"])["delta"] == h["delta"]
        assert c.account(b, h["h"], h["s"])["allowance"] == h["allowance"]
        assert 0 < challenge.reference(b)[0] < 100
        assert not ({"q2", "delta", "hidden", "forecast"} & c.worksheet(b).keys())


def test_channel_conflict_and_reversal():
    b = challenge.fixtures()["control0"][0]
    z = c.account(b, 20, 15)
    assert z == {
        "retail": 305,
        "inventory": 45,
        "q2": 260,
        "delta": 45,
        "allowance": 20,
    }
    dupe = b["reports"][0].copy()
    dupe[-1] = 0.63
    with pytest.raises(ValueError):
        c.reconcile({**b, "reports": [*b["reports"], dupe]})
    with pytest.raises(ValueError):
        c.posterior({**b, "net": 99888})
    assert challenge.loss(b, {"q2": 330, "delta": 1}, [0, 330, 1])["brier"] == 0
    assert challenge.loss(None, None, None) == {"brier": 1}


def test_mask_numbers_and_aids():
    assert review.masked(
        "S01",
        {
            "initial": [2, "why"],
            "observed": {"j": 2, "y": 5},
            "final": [[25] * 4, 1, 2, 3, 4, "text"],
        },
    ) == {"j": 2, "y": 5, "initial": "why", "final": "text"}
    assert review.masked(
        "R01",
        {"initial": ["claim"], "observed": {"X": None}, "final": [1, 2, 3, "text"]},
    )["final"] == ["text"]
    assert review.masked("S01", None) is None


def test_boundaries_with_fake_counter(monkeypatch):
    monkeypatch.setattr(packets, "count", len)
    assert packets.ok(["S01", 1, "why"], 0)
    assert not packets.ok(["S01", True, "why"], 0)
    assert not packets.ok(["S01", 1, "x" * 100], 0)
    assert not packets.ok(["S01", [25] * 3, 1, 2, 3, 4, "text"], 1)
    assert not packets.ok(["S01", [25] * 4, 1, 2, 1, 4, "text"], 1)
    assert packets.ok(["S01", [25] * 4, 1, 2, 3, 4, "text"], 1)
    assert not packets.ok(["R01", -101, 2, 3, *(["text"] * 5)], 1)
    assert not packets.ok(["R01", "a", "b", " "], 0)
    monkeypatch.setattr(challenge, "count", len)
    assert not challenge.valid(["T01", 100, 3, 2, "x" * 211])
    assert not challenge.valid(["T01", 2.2, 3, 2, "reason"])
    assert challenge.valid(["T01", 10, 3, 2, "reason"])


def test_receipts_cannot_be_rewritten(tmp_path):
    p = tmp_path / "a"
    p.write_text("first")
    receipt(tmp_path, "seal", ["a"], False)
    with pytest.raises(FileExistsError):
        receipt(tmp_path, "seal", ["a"], False)
    p.write_text("other")
    with pytest.raises(ValueError):
        receipt(tmp_path, "seal", ["a"], True)


def test_reversed_challenge(tmp_path):
    data, _ = extension.make(20)
    put(tmp_path / "cases.json", data)
    answers = {
        a: {key: [6, 7, 8, "text"] for key in data} for a in ("direct", "assisted")
    }
    mappings = []
    for j in (0, 1):
        texts, items = challenge.packets(tmp_path, answers, j)
        assert len(items) == 26 and all("h_s_mass" not in t for t in texts)
        mappings.append({k: v for k, v in items.values()})
        assert sum(v[0] == "direct" for v in mappings[-1].values()) == 12
    assert all(v == mappings[1][k][::-1] for k, v in mappings[0].items())


def test_forecast_excludes_target():
    old = {"level": {"R": 100, "O": 20, "C": 60, "E": 20}}
    now = {"level": {"R": 110, "O": 28, "C": 62, "E": 20}}
    cases = {"2025Q1": old, "2026Q1": now}
    out = m.filing_forecast(cases, ["units increased"])
    assert out == m.filing_forecast({**cases, "2026Q2": {}}, ["units increased"] * 5)
    assert sorted(out["q"]) == out["q"]
    assert out["carry_pct"] == pytest.approx(10)
    with pytest.raises(ValueError):
        historical.prepare([])


def test_primary_seals():
    main = read(pipeline.HERE / "summary.json")
    assert main["seals"]["inputs.sha256"] == pipeline.ANCHOR
    assert main["seals"]["final.sha256"] == pipeline.FINAL
    assert main["controlled"]["effects"]["brier"]["ties"] == 24
    assert main["repeat"]["111"]["n"] == 4800
    assert main["budgets"]["direct"]["inputs"] == main["budgets"]["assisted"]["inputs"]


def test_extension_seals_and_controls():
    extra = read(pipeline.HERE / "extension.json")
    assert extra["seal"] == challenge.TAIL and extra["start"] == challenge.HEAD
    assert extra["controls"] == [2, 2]
    assert (
        extra["budgets"]["direct"]["inputs"] == extra["budgets"]["assisted"]["inputs"]
    )
    assert extra["n"] == 24


def test_corruptions_are_paired():
    from research.hypogen2.reasoning_r9 import stress

    b = extension.make(904)[0]["T01"]
    a = stress.corrupt(b, True, False)
    assert len(c.reconcile(a)) == 5 and len(c.reconcile(b)) == 4
    assert [v[1:] for v in b["reports"]] == [v[1:] for v in a["reports"]]
    x = stress.corrupt(b, False, True)
    assert len(c.reconcile(x)) == 4
    assert sorted(v[-1] for v in c.reconcile(x)) == sorted(
        v[-1] for v in c.reconcile(b)
    )
    assert c.feasible(a) == c.feasible(x) == c.feasible(b)
    grid = stress.run([1])
    assert len(grid) == 5 and {v["n"] for v in grid.values()} == {24}


def test_generated_surface_excludes_replies(tmp_path):
    pytest.importorskip("tiktoken")
    from research.hypogen2.reasoning_r2.packets import encoding

    try:
        encoding()
    except (OSError, ValueError):
        pytest.skip("o200k_base unavailable in this offline environment")
    (tmp_path / "seed").write_text("720")
    (tmp_path / "PLAN.md").write_bytes((pipeline.HERE / "PLAN.md").read_bytes())
    budgets, sha = extension.prepare(tmp_path)
    assert budgets[:2] == budgets[2:]
    assert extension.prepare(tmp_path, True)[1] == sha
    assert all('"q2"' not in x.read_text() for x in tmp_path.glob("x*.txt"))
    (tmp_path / "x0.txt").write_text("altered")
    with pytest.raises(ValueError):
        extension.prepare(tmp_path, True)
