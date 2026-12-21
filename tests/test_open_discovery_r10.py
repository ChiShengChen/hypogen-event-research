"""Regression tests for open intervention search, reliability and post-hoc safety checks."""

from collections import Counter
from itertools import product

import numpy as np
import pytest

from research.hypogen2.reasoning_r2.sources import put, read
from research.hypogen2.reasoning_r10 import (
    evaluation,
    lock,
    packets,
    pipeline,
    review,
    worlds,
)
from research_app import intervention_discovery as model
from research_app.contrast_bounds import bounds, sensitivity
from research_app.mechanism_revision import contradiction, investigate
from research_app.source_dependence import audit


@pytest.mark.parametrize("seed", [0, 27, 800])
def test_balanced_separate_views(seed):
    obs, trials, keys = worlds.make(seed)
    assert (obs, trials, keys) == worlds.make(seed)
    assert len(obs) == len(trials) == len(keys) == 40
    for b in (0, 1):
        assert Counter(keys[k]["regime"] for k in packets.names(b)) == dict.fromkeys(
            worlds.KINDS, 5
        )
        assert Counter(keys[k]["profile"] for k in packets.names(b)) == dict.fromkeys(
            worlds.PROFILES, 5
        )
    for k, h in keys.items():
        assert set(obs[k]) == {"history", "deploy", "reports", "closed"}
        assert len(obs[k]["closed"]) == 18 and all(
            len(v) == 19 for v in obs[k]["reports"].values()
        )
        assert len(trials[k]) == 14 and len(obs[k]["history"]) == 12
        assert h["ace"] == {a: 2 * h["effects"].get(a, 0) for a in model.LEVERS}
        assert h["gain"] == h["delta"][h["context"]]
        if h["regime"] in ("context", "higher"):
            assert h["delta"][0] * h["delta"][1] < 0
        for a, b, dy in trials[k]:
            assert a[-1] == b[-1] and {a[:4], b[:4]} != set(obs[k]["deploy"])
            assert (
                abs(worlds.value(h["effects"], b) - worlds.value(h["effects"], a) - dy)
                <= 1
            )


def data():
    obs, t, _ = worlds.make(45)
    return obs["U01"], t["U01"]


@pytest.mark.parametrize("bad", ["1100", "1012x", None, 11, "", ["1"] * 5])
def test_bad_vectors(bad):
    with pytest.raises(ValueError):
        model.vector(bad)


def test_full_basis_recovers_contrasts_without_access_to_oracle():
    assert [len(model.terms(i)) for i in (1, 2, 3)] == [4, 14, 24]
    assert "Z" not in model.terms(3)
    effects = {"A": 4, "BC": -2, "CDZ": 6}
    m = {"weights": effects}
    for z in "01":
        for state in product("01", repeat=4):
            target = "".join(state)
            assert model.contrast(m, "0000", target, z) == worlds.value(
                effects, target + z
            ) - worlds.value(effects, "0000" + z)


@pytest.mark.parametrize("order", [0, 4, True])
def test_unknown_order(order):
    with pytest.raises(ValueError):
        model.terms(order)


def test_nonrandom_confounding_is_not_used_as_intervention():
    x, t = data()
    changed = {**x, "history": [[u, 1000 - y] for u, y in x["history"]]}
    r = investigate(x, t)
    q = investigate(changed, t)
    assert r["initial_associations"] != q["initial_associations"]
    assert r["model"] == q["model"]
    assert r["deployment"] == q["deployment"]


def test_hints_do_not_return_scored_answers():
    x, t = data()
    assert set(packets.hint(x)) == {
        "history_gaps",
        "smoothed_hit",
        "shared_errors_warning",
    }
    assert set(packets.hint(x, t)) == {"marginal", "deleted_error", "diagnostic"}
    assert packets.hint(x, t) == packets.hint(
        {**x, "deploy": ["0000", "1111"], "leader": "Z"}, t
    )
    assert packets.hint(x) == packets.hint(
        {**x, "reports": {k: v[:-1] + "1" for k, v in x["reports"].items()}}
    )


def test_matching_and_rank_guard():
    t = [["00000", "10000", 4]] * 10
    m = model.fit(t)
    assert m["rank"] == 1 and m["unresolved"]
    assert sum(m["leader"]) == pytest.approx(1)
    with pytest.raises(ValueError):
        model.fit(t[:2])
    with pytest.raises(ValueError):
        model.fit([*t, ["00000", "10001", 1]])
    with pytest.raises(ValueError):
        model.fit([*t, ["00000", "10000", float("nan")]])


def test_fit_respects_pair_order_and_direction():
    _, t = data()
    reverse = [[b, a, -y] for a, b, y in reversed(t)]
    for order in (1, 2, 3):
        m = model.fit(t, order)
        r = model.fit(reverse, order)
        assert r["weights"] == pytest.approx(m["weights"])
        assert r["modifier"] == m["modifier"]
        assert r["leader"] == pytest.approx(m["leader"])
        assert 0 <= r["variable"] <= 1
        assert m["models"] == {1: 1, 2: 56, 3: 211}[order]


def test_deleted_fit_predicts_omitted_measurement():
    _, t = data()
    m = model.fit(t, 1)
    design, y = model.design(t, model.terms(1))
    i = m["witness"] - 1
    x = np.delete(design, i, axis=0)
    beta = np.linalg.solve(x.T @ x + np.eye(4) * 0.35, x.T @ np.delete(y, i))
    assert m["expected"] == pytest.approx(design[i] @ beta)


def test_cancellation_certificate_handles_context_and_noise():
    base = [["00000", "10000", 9], ["00001", "10001", 11]] * 4
    assert contradiction(base) is None
    r = contradiction([*base, ["00001", "10001", 12]])
    assert r["violation"] == 1
    assert r["allowed"] == 2
    with pytest.raises(ValueError):
        contradiction(base, -1)
    assert (
        contradiction(
            [["00000", "10000", 3], ["10000", "11000", 5], ["00000", "11000", 14]] * 3
        )["violation"]
        == 3
    )


def test_certificate_cancels_actual_design():
    _, panels, keys = worlds.make(111)
    for k, t in panels.items():
        w = contradiction(t)
        if not w:
            continue
        assert keys[k]["regime"] != "constant"
        x, y = model.design(t, list(model.LEVERS))
        inds = np.array(w["rows"]) - 1
        weight = np.array(w["multipliers"])
        assert np.all(weight @ x[inds] == 0)
        assert weight @ y[inds] == w["signed_sum"]
        assert abs(w["signed_sum"]) > sum(abs(weight)) == w["allowed"]


def test_design_only_transitivity():
    t = [["00000", "01000", 2], ["01000", "11000", 6]]
    assert bounds(t, "0000", "1100", "0") == {"status": "positive", "interval": [6, 10]}
    assert bounds(t, "1100", "0000", "0")["interval"] == [-10, -6]
    assert bounds(t, "0100", "0100", "0")["interval"] == [0, 0]
    assert bounds(t, "0000", "1100", "1")["status"] == "unbounded"
    assert (
        bounds(t + [["00000", "11000", 4]], "0000", "1100", "0")["status"]
        == "inconsistent"
    )


def test_free_component_can_move_without_altering_experimental_record():
    obs, trials, keys = worlds.make(82)
    count = 0
    for k, x in obs.items():
        a, b = x["deploy"]
        for z, y in zip("01", keys[k]["delta"], strict=True):
            result = bounds(trials[k], a, b, z)
            if result["status"] == "unbounded":
                free = set(result["free_component"])
                assert a + z not in free and b + z in free
                assert all((u in free) == (v in free) for u, v, _ in trials[k])
                count += 1
            else:
                lo, hi = result["interval"]
                assert lo <= y <= hi
    assert count > 0


def test_false_independence_is_not_forced():
    sources = {"a": "0101011", "b": "0101010", "c": "1010100"}
    assert audit("010101", sources)["suspected"] == []
    a = audit("111111", {"a": "1100110", "b": "1100110", "c": "0111111"})
    assert a["suspected"] == ["a", "b"]
    assert a["contribution"]["a"] == a["contribution"]["b"]
    assert a["probability"] > 0.5
    assert (
        audit(
            "111111",
            {"a": "1100110", "b": "1100110", "c": "0111111"},
            deduplicate=False,
        )["probability"]
        < a["probability"]
    )


@pytest.mark.parametrize(
    "past,news",
    [
        ("111", {}),
        ("111111", {"a": "0", "b": "0"}),
        ("111111", {"a": "1111112", "b": "1111111"}),
    ],
)
def test_misaligned_feeds(past, news):
    with pytest.raises(ValueError):
        audit(past, news)


def test_last_day_prediction_separate_from_past():
    x, _ = data()
    a = audit(x["closed"], x["reports"])
    b = audit(
        x["closed"], {k: v[:-1] + str(1 - int(v[-1])) for k, v in x["reports"].items()}
    )
    assert a["accuracy"] == b["accuracy"]
    assert a["suspected"] == b["suspected"]
    assert a["probability"] == pytest.approx(1 - b["probability"])


def test_report_sensitivity():
    assert sensitivity(0.6, 0.2)["decision"] == "defer"
    assert sensitivity(0.9, 0.1)["decision"] == "high"
    assert sensitivity(0.1, 0.1)["decision"] == "low"
    assert sensitivity(0, 1)["interval"] == [0, 1]
    with pytest.raises(ValueError):
        sensitivity(0.5, -1)


@pytest.mark.parametrize(
    "invalid", [[1, 0, 0], [0, 0.2, 0.2, 0.1], [1, -1, 1, 0], [0, float("nan"), 0, 1]]
)
def test_invalid_distributions(invalid):
    with pytest.raises(ValueError):
        evaluation.brier(invalid, "A")


def test_primary_scoring_and_missing():
    assert evaluation.brier([0.25] * 4, "C") == 0.75
    assert evaluation.brier([0, 1, 0, 0], "A") == 2
    assert evaluation.chosen([0.5, 0.5, 0, 0]) == "A"
    h = worlds.make(19)[-1]["U01"]
    bad = evaluation.score(None, h, True)
    assert bad["brier"] == 2 and bad["link"] == 0 and "mae" not in bad
    r = [
        [int(h["leader"] == a) * 100 for a in model.LEVERS],
        100 * int(h["link"] != "-"),
        h["clone"][::-1],
        h["context"] * 100,
        h["link"][::-1],
        *h["delta"],
        100 * int(h["gain"] > 0),
        "ok",
    ]
    z = evaluation.score(r, h, True)
    assert z["link"] == z["clone"] == z["hit"] == z["direction"] == 1
    assert z["brier"] == z["mae"] == z["gain"] == z["variable"] == 0


def test_validity_limits(monkeypatch):
    monkeypatch.setattr(packets, "count", len)
    r = ["U01", [25] * 4, 90, "ab", 46, "BZ", 7, 8, 60, "reason"]
    assert packets.valid(r, 1) and packets.valid(r[:5] + ["reason"], 0)
    for i, value in [
        (1, [23] * 4),
        (2, True),
        (3, "xx"),
        (3, "bcf"),
        (4, -1),
        (5, "Z"),
        (6, float("inf")),
        (8, 102),
        (9, "x" * 208),
    ]:
        copy = r.copy()
        copy[i] = value
        assert not packets.valid(copy, 1)


def test_reverse_order_and_mask(tmp_path):
    obs, ex, _ = worlds.make(3)
    put(tmp_path / "public.json", obs)
    put(tmp_path / "trials.json", ex)
    arms = {
        a: {k: ["FLAG_HIDDEN", "plain text"] for k in obs}
        for a in ("direct", "assisted")
    }
    by = []
    for j in (0, 1):
        texts, lookup = review.material(tmp_path, j, arms, arms)
        assert all("FLAG_HIDDEN" not in t for t in texts)
        assert sum(order[0] == "direct" for k, order in lookup.values()) == 20
        by.append({k: order for k, order in lookup.values()})
    assert len(by[0]) == 42
    assert all(by[0][k] == by[1][k][::-1] for k in by[0])


def test_study_summary():
    s = read(lock.HERE / "summary.json")
    assert s["seals"][0] == pipeline.START and s["seals"][-1] == pipeline.END
    assert s["final"]["n"] == 40 and s["repeat"]["n"] == 2000
    assert all(m["direct"]["input"] == m["assisted"]["input"] for m in s["budgets"])
    assert s["post_hoc_refutation"]["strata"]["constant"]["rejected"] == 0


def test_matched_removal_changes_only_marginal(monkeypatch):
    import json

    from research.hypogen2.reasoning_r2.sources import encode
    from research.hypogen2.reasoning_r10 import removal

    x, t = data()
    original = {"id": "U01", "matched": t, "note": packets.hint(x, t)}

    def local_cost(line):
        return len(line.replace(" ~", "~"))

    monkeypatch.setattr(removal, "count", local_cost)
    line = encode(original).decode() + " ~ ~\n"
    new = removal.strip(line)
    assert local_cost(new) == local_cost(line)
    decoded = json.JSONDecoder().raw_decode(new)[0]
    del original["note"]["marginal"]
    assert decoded == original


def test_absent_link_not_classified_as_assured_independence():
    t = [["00000", "01000", 3], ["01000", "11000", 6]]
    r = bounds(t, "1000", "1100", "0")
    assert r["status"] == "unbounded" and r["next_test"] == ["10000", "11000"]


def test_exact_control_scenarios():
    controls = review.controls()
    for context, _ in controls.values():
        z = context["closed"]
        assert [i for i, a in enumerate(z) if a != context["reports"]["a"][i]] == [0, 3]
        assert context["reports"]["a"] == context["reports"]["b"]


def test_outside_family_isolated():
    from research.hypogen2.reasoning_r10.stress import robustness

    result = robustness([186])
    assert all(s["n"] == 40 for s in result.values())
    assert (
        result["original"]["design_only"]["unbounded"]
        == result["four_way"]["design_only"]["unbounded"]
    )


def test_consistency_only_flags_no_rewrite():
    from research_app.mechanism_revision import consistency

    s = consistency(3, -4, 0.2, 0.2)
    assert s["plug_in"] == 0.8 and s["direction_disagrees"] and s["reported"] == 0.2
    assert consistency(-1, 5, 0.3, 0.3)["gap"] == 0
    assert consistency(0, 0, 0.8, 0.4)["plug_in"] == 0
    with pytest.raises(ValueError):
        consistency(0, 1, 10, 40)
