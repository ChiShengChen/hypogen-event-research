"""Public fixtures only. No private answer keys or snapshots are needed."""

from copy import deepcopy
from itertools import product

import pytest

from research.hypogen2.reasoning_r11 import evaluation, packets, policies, worlds
from research.hypogen2.reasoning_r11.__main__ import demo
from research_app.active_contrasts import evaluate, plan
from research_app.experiment_session import enumerate_tests, step
from research_app.filing_experiments import bridge, catalog, choose, forecast, tags
from research_app.source_shift import monitor

DEPLOY = ["0000", "1100"]
MENU = [["00000", "10000", 1], ["11000", "10000", 2], ["00001", "01001", 1]]
CASE = {"deploy": DEPLOY, "seen": [], "menu": MENU}


def test_path_requires_two():
    x = step(CASE)
    assert x["stages"][0]["plan"] == [1, 2]
    assert x["stages"][0]["width_ceiling"] == [6.0, None]
    assert step(CASE, [[1, 5]])["next"]["test"] == 2
    end = step(CASE, [[1, 5], [2, -3]])
    assert end["next"] is None and end["remaining"] == 0
    assert end["bounds"][0]["interval"] == [5, 11] and end["bounds"][1]["sign"] is None


def test_override_adapts():
    assert step(CASE, [[2, 1]])["next"]["test"] == 1
    assert step(CASE, [[3, 1], [1, 5]])["bounds"][0]["status"] == "unbounded"


def test_generator():
    d = demo()
    assert d["result"]["bounds"][0]["interval"] == [3, 7]
    assert d["result"]["bounds"][1]["interval"] == [-6, -4]
    s = d["case"]["settings"]
    assert enumerate_tests(s[::-1]) == enumerate_tests(s)
    assert all(a[-1] == b[-1] for a, b, _ in enumerate_tests(s))


@pytest.mark.parametrize(
    "invalid", [[], ["00000", "00000"], ["invalid"], ["00000", "11000", "11001"]]
)
def test_settings(invalid):
    with pytest.raises(ValueError):
        enumerate_tests(invalid)


@pytest.mark.parametrize(
    "readings",
    [
        [[1, 0], [1, 1]],
        [[4, 1]],
        [[0, 0]],
        [[True, 3]],
        [[2, float("nan")]],
        [[2, False]],
        [[1, 0], [2, 1], [3, 3]],
    ],
)
def test_bad_replies(readings):
    with pytest.raises(ValueError):
        step(CASE, readings)


@pytest.mark.parametrize(
    "extra",
    [
        {"context": 1},
        {"truth": [1, 1]},
        {"responses": [1, 2, 3]},
        {"settings": []},
        {"closed": "111"},
    ],
)
def test_no_extra_fields(extra):
    with pytest.raises(ValueError):
        step({**CASE, **extra})


def test_nonpositive_includes_zero():
    r = evaluate([["00000", "11000", -1, 1], ["00001", "11001", 1, 1]], DEPLOY)
    assert [m["status"] for m in r] == ["nonpositive", "unclear"]


def test_joint_bounds_and_negative_cycle():
    r = [["00000", "11000", 1, 2], ["00000", "01000", 2, 1], ["01000", "11000", 2, 1]]
    assert evaluate(r, DEPLOY)[0]["interval"] == [2, 3]
    with pytest.raises(ValueError, match="contradictory"):
        evaluate(r + [["11000", "00000", 1, 0]], DEPLOY)


def test_interval_against_full_enumeration():
    rows = [
        ["00000", "01000", -2, 2],
        ["01000", "11000", 5, 1],
        ["00000", "11000", 1, 2],
    ]
    values = [
        v
        for u, v in product(range(-10, 11), repeat=2)
        if abs(u + 2) <= 2 and abs(v - u - 5) <= 1 and abs(v - 1) <= 2
    ]
    assert evaluate(rows, DEPLOY)[0]["interval"] == [min(values), max(values)]


@pytest.mark.parametrize(
    "menu",
    [
        [["00000", "11001", 1]],
        [["00000", "11000", -1]],
        [["00000", "xx000", 2]],
        [["00000", "11000", float("inf")]],
    ],
)
def test_bad_menu(menu):
    with pytest.raises(ValueError):
        plan([], menu, DEPLOY, budget=1)


def test_unbiased_tie_and_new_evidence():
    menu = [["00000", "11000", 1], ["00001", "11001", 1], ["00000", "11000", 0]]
    assert plan([], menu[:2], DEPLOY, budget=1, p_high=0.8)["pick"] == 2
    assert plan([], menu[:2], DEPLOY, budget=1, p_high=0.2)["pick"] == 1
    # Break the equal-priority tie. The high-traffic alternative is less precise.
    menu[1][2] = 2
    assert (
        plan([["00000", "11000", 4, 1]], menu, DEPLOY, used=[1], budget=1)["pick"] == 2
    )
    assert (
        plan([["00000", "11000", 0, 1]], menu, DEPLOY, used=[1], budget=1)["pick"] == 3
    )


def test_reproducible_table_and_guarantee():
    public, truth = worlds.make(92)
    assert (public, truth) == worlds.make(92)
    assert len(public) == 32
    assert {t["kind"] for t in truth.values()} == set(worlds.LAWS)
    for k, c in public.items():
        h = truth[k]
        assert "surface" not in c and len(c["menu"]) == 12
        snapshot = deepcopy(c)
        p = step(c)
        first, second = p["stages"][0]["plan"]
        actual = evaluate(policies.acquired(c, h, [first, second]), c["deploy"])
        for ceiling, r, y in zip(
            p["stages"][0]["width_ceiling"], actual, h["truth"], strict=True
        ):
            if ceiling is not None:
                lo, hi = r["interval"]
                assert lo <= y <= hi and hi - lo <= ceiling
        assert c == snapshot


def test_blocked_targets_and_replay():
    p, h = worlds.make(87)
    k = next(k for k, x in h.items() if x["graph"] == "blocked")
    all_rows = p[k]["seen"] + [policies.reveal(p[k], h[k], i) for i in range(1, 13)]
    assert any(x["interval"] is None for x in evaluate(all_rows, p[k]["deploy"]))
    m = policies.machine(p[k], h[k])
    assert m["policies"]["hindsight"]["rate"] <= 0.5
    a, b = m["choices"]["adaptive"]
    assert b == step(p[k], [[a, h[k]["responses"][a - 1]]])["next"]["test"]


def test_drift_does_not_use_pending_label():
    c = "0" * 18
    broken = {k: "0" * 12 + "1" * 6 + "1" for k in "abc"}
    m = monitor(c, broken)
    assert m["mode"] == "reestimate" and m["probability"] < 0.5
    opposite = monitor(c, {k: v[:-1] + "0" for k, v in broken.items()})
    assert opposite["alert"] == m["alert"]
    assert opposite["probability"] > 0.5
    silent = monitor(c, {k: "0" * 18 + "1" for k in "abc"})
    assert not silent["alert"] and silent["probability"] > 0.5


def test_defer_when_weak():
    x = monitor("0" * 18, {k: "0" * 12 + "0101011" for k in "abc"})
    assert x["mode"] == "defer" and x["probability"] == 0.5


def test_bad_closed_day():
    with pytest.raises(ValueError):
        monitor("0" * 18, {"a": "0" * 19, "b": "0" * 18})


def history():
    return {
        q: {"level": {"R": 100, "C": c, "E": e, "O": 100 - c - e}}
        for q, c, e in [("2025Q1", 60, 20), ("2025Q2", 57, 20), ("2026Q1", 52, 22)]
    }


def test_margin_is_in_percentage_points():
    h = history()
    m = bridge(h)
    assert m == pytest.approx({"gross": 8, "burden": -2, "change": 6})
    assert evaluation.target(
        {"history": h}, {"level": {"R": 50, "O": 14}}
    ) == pytest.approx(5)
    assert evaluation.target({"history": h}, None) is None
    assert evaluation.real([5, 99, "text"], None)["mae"] is None


def test_scoped_search():
    h = history()
    index = [["timing"], ["cost", "mix"], ["price"]]
    assert choose(h, index, {}) == 2
    assert choose(h, index, {2: "Costs declined by 5% due to lower input costs."}) == 1
    assert "timing" in tags("one-time gain")
    assert forecast(h, {1: "one-time gain"})["estimate"] == pytest.approx(1.5)
    assert forecast(h, {1: "ongoing charges"})["estimate"] == pytest.approx(4.5)
    docs = [{"quote": q} for q in ["generic"] * 6 + ["temporary price changes"]]
    assert docs[-1] in catalog(docs)


def test_invalid_predictions_do_not_remove_design_credit():
    c = {**CASE, "seen": [["00000", "11000", 4, 0]]}
    _, r = evaluation.metrics(c, {"truth": [4, -2], "gain": 4, "context": 0}, [], None)
    assert r["rate"] == 0.5 and r["brier"] == 1 and r["mae"] is None
    _, s = evaluation.metrics(
        c,
        {"truth": [4, -2], "gain": 4, "context": 0},
        [],
        ["P", "N", 4, -2, 0, 100, "x"],
    )
    assert s["false_certainty"] == 0.5 and s["status"] == 0.5 and s["mae"] == 0


def test_caps_and_ratings(monkeypatch):
    monkeypatch.setattr(packets, "count", len)
    assert packets.valid(["S01", 12, "ok"], 0)
    assert not packets.valid(["R01", 7, "ok"], 0)
    assert not packets.valid(["R01", 1, " words" * 80], 0)
    assert not packets.valid(["S01", "P", "N", 0, 0, 50, 101, "invalid"], 2)
    assert not packets.valid(["R01", float("nan"), 12, "bad"], 2)
    assert evaluation.real([-1, 75, "x"], 0) == {
        "mae": 1,
        "direction": 1,
        "brier": 0.5625,
    }


def test_blind_review_alternates_and_hides_unused_keys(tmp_path):
    from research.hypogen2.reasoning_r2.sources import put
    from research.hypogen2.reasoning_r11 import judging

    p, h = worlds.make(17)
    for row in h.values():
        row["responses"][2] = 999888
    for k, x in [("public", p), ("secret", h), ("issuers", {})]:
        put(tmp_path / (k + ".json"), x)
    answers = [
        {a: {k: r for k in p} for a in packets.ARMS}
        for r in (
            [1, "first"],
            [2, "second"],
            ["U", "U", 999888, 999888, 50, 50, "end"],
        )
    ]
    order = []
    for j in (0, 1):
        texts, index = judging.material(tmp_path, j, answers)
        assert not any(
            v in "".join(texts) for v in ["999888", "proposal", "context_label"]
        )
        order.append({k: o for k, o in index.values()})
        assert sum(o[0] == "direct" for o in order[-1].values()) == 16
    assert all(o == order[1][k][::-1] for k, o in order[0].items())


def test_seal_detects_edit(tmp_path):
    from research.hypogen2.reasoning_r6.pipeline import receipt

    f = tmp_path / "wave"
    f.write_text("first")
    expected = receipt(tmp_path, "s", ["wave"], False)
    assert receipt(tmp_path, "s", ["wave"], True) == expected
    f.write_text("changed")
    with pytest.raises(ValueError, match="receipt"):
        receipt(tmp_path, "s", ["wave"], True)


def test_audit_shows_both_signed_paths():
    from research_app.contrast_review import review

    rows = [
        ["00000", "11000", 1, 2],
        ["01000", "00000", -2, 1],
        ["01000", "11000", 2, 1],
    ]
    out, unknown = review(rows, DEPLOY, ["N", "U"], [-5, 3])
    assert out["paths"] == {"lower": [-2, 3], "upper": [1]}
    assert out["interval"] == [2, 3] and out["status_conflict"]
    assert out["within"] is False and out["suggested"] == 2.5
    assert unknown["paths"] is None and unknown["within"] is None
    assert unknown["suggested"] == 3 and unknown["extrapolation"]


def test_consistent_estimate_unchanged_and_missing_sign_flagged():
    from research_app.contrast_review import review

    lo, hi = review([["11000", "00000", -2, 3]], DEPLOY, ["?", "P"], [-1, 1])
    assert lo["suggested"] == -1 and lo["within"]
    assert hi["status_conflict"] and hi["status"] == "U"
    with pytest.raises(ValueError):
        review([], DEPLOY, ["P", "Q"], [1, 1])


def test_paths_reconstruct_across_families():
    from research_app.contrast_review import review

    public, h = worlds.make(33)
    for k, x in public.items():
        rows = policies.acquired(x, h[k], [2, 3])
        checks = review(rows, x["deploy"], ["U", "U"], [0, 0])
        for z, c in enumerate(checks):
            if c["extrapolation"]:
                continue
            for name, v, side in zip(
                ["lower", "upper"], c["interval"], [-1, 1], strict=True
            ):
                total = 0
                cur = x["deploy"][0] + str(z)
                for t in c["paths"][name]:
                    a, b, y, n = rows[abs(t) - 1]
                    if t < 0:
                        a, b, y = b, a, -y
                    assert a == cur
                    cur = b
                    total += y + side * n
                assert total == v and cur == x["deploy"][1] + str(z)
