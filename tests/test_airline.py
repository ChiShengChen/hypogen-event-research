import math
from itertools import product
import pytest

from research import airline_generation as gen
from research import airline_evaluation as ev
from research import airline_scenarios as scenarios
from research.statement_evaluation import read


def test_same_calibration_for_both_prompts():
    c = gen.inputs(2024)[0]
    values = [gen.calibrate(c, m) for m in (-200, -8, 0, 8, 200)]
    assert len({p["sigma"] for p in values}) == 1
    assert len({p["probs"][1] for p in values}) == 1
    assert all(sum(p["probs"]) == pytest.approx(1) for p in values)
    assert values[2]["up_if_outside"] == 0.5
    assert values[1]["up_if_outside"] + values[-2]["up_if_outside"] == pytest.approx(1)
    assert [gen.zone(m) for m in (-1.1, -1, 1, 1.1)] == ["bear", "base", "base", "bull"]


def test_operating_bridge():
    c = gen.inputs(2024)[1]
    a = gen.anchor(c)
    for p, l, v, cost, x in product(
        (0.92, 1.15), (0.95, 1.03), (0.90, 1.10), (0.97, 1.07), (0.9, 1.2)
    ):
        b = gen.close(
            dict(
                yield_c=a["yield_c"] * p,
                asm=a["asm"] * v,
                load_pct=a["load_pct"] * l,
                casm_c=a["casm_c"] * cost,
                other=a["other"] * x,
            )
        )
        t = ev.effects(a, b)
        assert sum(t.values()) == pytest.approx(b["op"] - a["op"])
        assert t["price"] + t["traffic"] + t["other"] == pytest.approx(
            b["total"] - a["total"]
        )
    assert ev.leader_credit({"a": 4, "b": -4}, {"a": 2, "b": 0}) == 0.5
    assert ev.leader_credit({"a": -4}, {"a": 3}) == 0
    assert ev.leader_credit({"a": -4}, {"a": 0}) == 0


def test_no_future_or_identifiers():
    for year in gen.YEARS:
        for c in gen.inputs(year):
            p = gen.packet(c)
            assert set(p) == {"anchor", "q1", "q1_prior", "q2_prior"}
            assert all(not isinstance(v, str) for r in p.values() for v in r.values())
            assert p == gen.packet(c | {"outcome": {"op": 1e8}, "issuer": "ATTACK"})
            for row in ("q1", "q1_prior", "q2_prior"):
                raw = c[row]
                assert gen.close(gen.drivers(raw))["op"] == pytest.approx(
                    raw["op"], abs=1.00001
                )


def test_invalid_and_reconciled():
    c = gen.inputs(2024)[0]
    p = gen.anchor(c)
    assert "invalid" in gen.economic_path(c, p | {"load_pct": 102}, True)
    assert "invalid" in gen.economic_path(c, p | {"asm": 0}, True)
    assert "invalid" in gen.economic_path(c, p | {"yield_c": math.nan}, True)
    assert "invalid" in gen.economic_path(c, p | {"op": p["total"] + 1}, False)
    raw = p | {"op": p["op"] + 750}
    a, b = (gen.economic_path(c, raw, f) for f in (False, True))
    assert a["op"]["amount"] - b["op"]["amount"] == pytest.approx(750)
    assert b["op"]["zone"] == "base"


def test_numeric_gate_including_boundary_and_wrong_sign():
    c = gen.inputs(2024)[0]
    d = c["q2_prior"]["total"]
    base = gen.anchor(c)
    obs = base | {"total": base["total"] + 0.06 * d, "op": base["op"] + 0.04 * d}
    y = dict(data=obs, base=base, denom=d, realized=ev.effects(base, base))
    p = gen.economic_path(
        c,
        base | {"total": base["total"] + 0.03 * d, "op": base["op"] + 0.02 * d},
        False,
    )
    r = ev.assess(y, p)[0]
    assert r["joint"] and not r["tight"] and r["wide"]
    bad = gen.economic_path(
        c, base | {"total": base["total"] + 0.0299 * d, "op": obs["op"]}, False
    )
    assert not ev.assess(y, bad)[0]["joint"]
    y["data"]["op"] = base["op"] + 0.009 * d
    assert not ev.assess(y, p)[0]["joint"]
    assert not ev.assess(y, {"invalid": "bad"})[0]["joint"]


def test_conditional_breakpoints():
    for c in gen.inputs(2024):
        ref = gen.anchor(c)
        p = gen.economic_path(c, gen.packet(c)["anchor"], True)
        t = scenarios.thresholds(c, p)
        for j in (-1, 0, 1):
            boundary = j * c["q2_prior"]["total"] / 100
            goal_r = ref["total"] + boundary
            goal_o = ref["op"] + boundary
            levels = t[str(j)]
            f = p["implied"]
            assert gen.close(f | {"yield_c": levels["yield_c_for_R"]})[
                "total"
            ] == pytest.approx(goal_r)
            assert gen.close(f | {"casm_c": levels["casm_c_for_O"]})[
                "op"
            ] == pytest.approx(goal_o)
            assert gen.close(f | {"yield_c": levels["yield_c_for_O"]})[
                "op"
            ] == pytest.approx(goal_o)
            assert levels["rpm_for_R"] * f["yield_c"] / 100 + f[
                "other"
            ] == pytest.approx(goal_r)
        assert gen.close(p["implied"] | {"casm_c": t["break_even"]})[
            "op"
        ] == pytest.approx(0, abs=1e-8)


def test_threshold_does_not_depend_on_other_arms():
    c = gen.inputs(2024)[0]
    a = gen.anchor(c)
    principal = {"first": a, "rival": a}
    alt = {"first": a | {"asm": a["asm"] * 1.2}, "rival": a}
    left = gen.derive(c, {"direct": principal, "economic": principal})
    right = gen.derive(c, {"direct": alt, "economic": principal})
    assert left["economic"] == right["economic"]
    assert left["direct_closed"] != right["direct_closed"]


def test_duplicate_years_do_not_inflate_company_count():
    rows = [
        {"year": y, "issuer": s, "method": m, "x": float(m == "x")}
        for s, y, m in product(["A", "B"], gen.YEARS, ["x", "y"])
    ]
    result = ev.compare(rows, "x", "y", "x")
    assert result["companies"] == 2 and result["events"] == 4
    assert result["two_sided_flip"] == 0.5
    t = {"a": {"two_sided_flip": 0.04}, "b": {"two_sided_flip": 0.05}}
    ev.holm(t)
    assert t["a"]["holm"] == t["b"]["holm"] == 0.08


def test_archive_consistency():
    rows = []
    for year in gen.YEARS:
        result = gen.run(year, limit=0)
        assert sum(1 for _ in (gen.ROOT / str(year) / "calls").glob("*.json")) == 16
        for c, o in zip(gen.inputs(year), ev.actuals(year), strict=True):
            with pytest.raises(ValueError):
                ev.labels(c, o | {"year": year - 1})
            with pytest.raises(ValueError):
                ev.labels(c, o | {"source": o["source"] | {"reported": c["cutoff"]}})
            group, t = ev.evaluate(c, o, result[c["issuer"]])
            assert all(
                len([v for v in t if v["method"] == r["method"]]) == 5
                for r in group
                if r["valid"]
            )
            for r in group:
                assert (not r["joint"] or r["directions"]) and (
                    not r["tight"] or r["joint"]
                )
                assert not r["joint"] or r["wide"]
            rows.extend(group)
    assert len(rows) == 16 * len(ev.METHODS)
    assert ev.summary(rows) == read(gen.ROOT / "results.json")


def test_observational_equivalence_and_solver():
    from research import (
        airline_twins as tw,
        airline_diagnostics as audit,
        airline_precision as precision,
    )
    from collections import defaultdict, Counter

    packets = tw.build()
    pairs = defaultdict(list)
    signs = Counter()
    for i, b in enumerate(packets):
        assert len({r["issuer"] for r in b}) == len(b) == 8
        for r in b:
            pairs[r["pair"]].append((i, r))
            t = r["truth"]
            signs[r["kind"], t["first_m"] > 0] += 1
            assert audit.assess(tw.solve(r["data"]), t)["both"]
            assert precision.certify(r["data"], 0.0)[1] == t["winner"]
    assert len(pairs) == 32 and set(signs.values()) == {16}
    for (i, x), (j, y) in pairs.values():
        assert i != j
        assert audit.no_cue(x["data"]) == audit.no_cue(y["data"])
        assert x["truth"]["winner"] != y["truth"]["winner"]
        assert x["data"]["current"]["load_pct"] != y["data"]["current"]["load_pct"]
    r = precision.sensitivity(packets)
    assert r[0]["paired_oracle"] == 0.5 and r[-1]["paired_oracle"] == 1
    assert r[0]["certified"] == 0 and r[-1]["certified"] == 64
    assert all(not a["wrong_certificates"] for a in r)


def test_twin_ledger():
    from research import airline_twins as tw, airline_diagnostics as audit

    b, answers = tw.run(limit=0)
    rows, pairs, details = audit.twins(b, answers)
    assert len(rows) == 192 and len(pairs) == 96
    assert details == read(tw.ROOT / "results.json")
    assert details["all"]["solver"]["both"] == 32
    for m in ("direct", "economic"):
        t = details["all"][m]
        assert t["n"] == t["pair_ok"] + t["same"] + t["reversed"]
        assert t["sides"] == 2 * t["pair_ok"] + t["same"]


def test_one_sided_support_and_real_separation():
    import csv
    from research.airline_diagnostics import directional

    with (gen.ROOT / "scores.csv").open() as f:
        rows = list(csv.DictReader(f))
    r = directional(rows)
    assert r == read(gen.ROOT / "direction_audit.json")
    assert r["total"]["classes"] == {"bear": 12, "base": 4}
    assert r["total"]["economic"]["balanced"] is None
    assert r["total"]["always_bear"]["correct"] == 12
    assert len({(x["issuer"], x["year"]) for x in rows}) == 16


def test_rounded_task():
    from research import airline_abstention as ab, airline_abstention_score as result
    from research.airline_precision import interval, certify

    assert interval(77.5, 1) == (78.0, 77.5, 78.5)
    assert interval(82.1, 1) == interval(82.4, 1)
    batches, ans = ab.run()
    rows, metrics = result.evaluate(batches, ans)
    assert metrics == read(ab.ROOT / "results.json")
    assert len(rows) == 128
    for block in batches:
        for item in block:
            p = ab.packet(item)
            assert isinstance(p["current"]["load_pct"], float)
            assert p["current"]["load_pct"].is_integer()
            assert certify(item["data"], 1.0) == certify(p, 1.0)
    for method, m in metrics["all"].items():
        assert m["clear"] == 40 and m["unclear"] == 24
        assert m["correct"] == m["clear_correct"] + 24 - m["forced"]
        assert m["abstain"] == 24 - m["forced"] + m["overabstain"]
