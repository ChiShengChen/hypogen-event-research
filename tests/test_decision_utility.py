"""Independent checks of information, one-step value, query construction and archived scoring."""

import csv
import json
import math
from collections import Counter, defaultdict
from copy import deepcopy
from itertools import product
import pytest

from research.decision_inputs import ROOT, auto_plan, automotive, inputs
from research.decision_utility import METHODS, design, KEYS, proposals, select, worlds
from research.prior_probe import QUESTIONS
from research.decision_expand import sweep
from research.decision_reveal import resolve
from research.decision_score import evaluate
from research.revenue_identification import leaders
from research.decision_control import weighted


def read(name):
    with (ROOT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def archive():
    return resolve()


def test_auto_arithmetic():
    cohort = list(automotive())
    assert len(cohort) == 8
    assert {c["quarter"] for c in cohort} == {
        f"{y}Q{q}" for y in range(2023, 2027) for q in [1, 3]
    }
    orig = {c["id"]: c for c in cohort}
    fake = deepcopy(orig)
    for row in fake.values():
        row["y"]["P"] += 999
        row["y"]["M"] -= 999
    assert auto_plan(fake) == auto_plan(orig)


def test_objectives_by_independent_contingencies(archive):
    items, _, tables, _, _ = archive
    for i, options in tables.items():
        x = items[i, "none"]["task"]["bridge"]
        v, f = x["V"][0], x["F"][0]
        b = max(abs(v), abs(f))
        samples = []
        for p in range(x["P"][0], x["P"][1] + 1):
            for m in range(x["M"][0], x["M"][1] + 1):
                if not x["sum"][0] <= p + v + m + f <= x["sum"][1]:
                    continue
                labels = "".join(
                    k
                    for k, z in zip(KEYS, [p, v, m, f])
                    if abs(z) == max(abs(p), abs(m), b)
                )
                bits = (p > 0, abs(p) > b, abs(p) >= b, m > 0, abs(m) > b, abs(m) >= b)
                samples.append((bits, labels))
        n = len(samples)
        for o in options.values():
            j = QUESTIONS.index(o["question"])
            by = Counter((bits[j], s) for bits, s in samples)
            sizes = Counter(bits[j] for bits, s in samples)
            labels = Counter(s for _, s in samples)
            mi = sum(
                c / n * math.log2(c * n / (sizes[z] * labels[s]))
                for (z, s), c in by.items()
            )
            assert o["information"] == pytest.approx(mi, abs=1e-10)
            # Explicitly search all 16 contingent two-answer decisions.
            value = (
                max(
                    sum(
                        cnt
                        for (answer, l), cnt in by.items()
                        if (a if answer else b1) in l
                    )
                    for a, b1 in product(KEYS, repeat=2)
                )
                / n
            )
            assert value == pytest.approx(o["decision"], abs=1e-12)
            assert value + 1e-12 >= o["no_query"]
            assert o["n"] == n


def test_generated_scenarios(archive):
    items, _, tables, _, _ = archive
    for i, options in tables.items():
        x = items[i, "none"]["task"]["bridge"]
        for o in options.values():
            for a in ("yes", "no"):
                branch = o[a]
                assert bool(branch["n"]) == bool(branch["examples"])
                assert set(branch["actions"] + branch["local_actions"]) <= set(
                    branch["examples"]
                )
                for k, values in branch["examples"].items():
                    p, v, m, f = values
                    assert x["sum"][0] <= sum(values) <= x["sum"][1]
                    assert all(x[j][0] <= z <= x[j][1] for j, z in zip(KEYS, values))
                    assert k in leaders(dict(zip(KEYS, values)))
                    b = max(abs(v), abs(f))
                    assert (
                        p > 0,
                        abs(p) > b,
                        abs(p) >= b,
                        m > 0,
                        abs(m) > b,
                        abs(m) >= b,
                    )[QUESTIONS.index(o["question"])] == (a == "yes")


def test_weighted_crosscheck(archive):
    items, picks, tables, cases, _ = archive
    for i, table in tables.items():
        item = items[i, "none"]
        q = select(table, item["first"]["top"], item["native"])[1]
        for sig, key in [(None, "decision"), (2, "local")]:
            scores = weighted(
                item["task"], cases[i]["scale"], item["first"]["top"], sig
            )
            assert q[key] == "".join(scores["decision"])
            if sig is None:
                for k in ["falsify", "information"]:
                    assert q[k] == "".join(scores[k])


def test_identical_inputs_reused(archive):
    rows = evaluate(*archive)
    assert len(rows) == 960
    refs = {}
    for r in rows:
        k = (r["id"], r["cue"], r["question"])
        val = (r["receipt"], r["item"], r["top"], r["gold"])
        assert refs.setdefault(k, val) == val
        assert set(r["actual"]) <= set(r["gold"])
        assert r["hit"] == r["initial_hit"] + r["rescued"] - r["harmed"]
    assert len(refs) == 465
    assert len({(v[0], v[1]) for v in refs.values()}) == 465


def test_sweep_bruteforce():
    for i in [-5, -2, 0, 1, 4]:
        x = dict(P=[-8, 8], M=[-8, 8], V=[1, 1], F=[-2, -2], sum=[i - 1, i + 1])
        states = worlds(x)
        for k, absolute, t, score in sweep(states):
            good = lambda s: (abs(s[k]) if absolute else s[k]) >= t
            expected = sum(
                max(sum(j in w["label"] and good(w) == a for w in states) for j in KEYS)
                for a in [False, True]
            )
            assert score == expected


def test_expansion_and_matrix():
    expanded = read("expanded")
    assert len(expanded) == 192
    assert all(
        (float(r["expanded_U"]) - float(r["original_U"]) > 1e-12)
        == bool(int(r["changed"]))
        for r in expanded
    )
    assert all(r["changed"] == "1" or r["before"] == r["top"] for r in expanded)
    matrix = read("matrix")
    assert len(matrix) == 384
    lookup = {(x["id"], x["letter"]): x for x in matrix}
    assert len(lookup) == 384
    for r in read("outcomes"):
        if r["cue"] == "none":
            z = lookup[r["id"], r["letter"]]
            assert (r["receipt"], r["item"], r["top"]) == (
                z["receipt"],
                z["item"],
                z["top"],
            )


def test_price_transfer_and_matched_receipts():
    fixed = {(r["id"], r["cue"]): r for r in read("fixed")}
    assert len(fixed) == len(read("fixed")) == 192
    keys = ("receipt", "item", "top", "answer", "hit", "actual", "confidence", "gold")
    for origin in ("matrix", "outcomes"):
        for r in read(origin):
            if r["question"] == "abs(P) >= B":
                f = fixed[r["id"], r.get("cue", "none")]
                assert all(f[k] == r[k] for k in keys)
    assert all(r["hit"] == str(int(r["top"] in r["actual"])) for r in fixed.values())


def test_tie_and_pair_audit():
    for r in read("diagnostics"):
        assert r["n"] == r["decision_tied"] == r["native_optimal"]
    p = {(r["source"], r["group"], r["a"], r["b"]): r for r in read("paired")}
    for r in read("exploratory_pairs"):
        assert int(r["a_correct"]) - int(r["b_correct"]) == int(r["wins"]) - int(
            r["losses"]
        )
        for label in ("wins", "losses"):
            assert sum(map(int, r[label + "_by_quarter"].split())) == int(r[label])
        k = (r["source"], r["group"], r["a"], r["b"])
        if k in p:
            assert all(
                float(r[col]) == pytest.approx(float(p[k][col]))
                for col in ("change", "lo", "hi")
            )


def test_tip_partitions():
    ps = {
        (r["source"], r["group"]): r
        for r in read("exploratory_pairs")
        if r["a"] == "local" and r["b"] == "fixed"
    }
    for source in ("original", "auto"):
        for field in ("n", "wins", "losses", "a_correct", "b_correct"):

            def metric(group):
                return int(ps[source, group][field])

            assert metric("all") == metric("none") + metric("correct_tip") + metric(
                "wrong_tip"
            )
            assert metric("wrong_tip") >= metric("followed_wrong")
