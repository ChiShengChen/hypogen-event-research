"""Check masks, observed bits, all two-action partitions, reuse and conditional reports."""

from collections import Counter
from copy import deepcopy
import csv
from itertools import combinations, product
from math import fsum
from pathlib import Path
import json
import pytest
from research.issuer_transfer import (
    normalize,
    raw,
    masked,
    design,
    jobs,
    run,
    ROOT,
    CUES,
    KEYS,
    METHODS,
    bit,
    digest,
)
from research.issuer_pairs import coverage, compare, plan
from research.issuer_score import panels, paired, summarize
from research.revenue_queries import worlds
from research.decision_utility import mass
from research.revenue_identification import leaders


def read(name):
    with (ROOT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def test_public_sources_and_rounding():
    data = raw()
    assert len(data) == len({r["id"] for r in data}) == 54
    assert len({r["url"] for r in data}) == 18
    assert all(r["url"].startswith("https://") for r in data)
    cases, check = normalize(data)
    assert Counter(t["issuer"] for t in cases.values()) == {
        "BASF": 34,
        "GM": 12,
        "Michelin": 6,
    }
    assert {r["id"] for r in check if r["out_of_range"]} == {"B26Q15", "B26Q31"}
    assert [
        (r["id"], r["actual"], r["raw_actual"])
        for r in check
        if r["actual"] != r["raw_actual"]
    ] == [("T26Q3", "MF", "M")]
    assert cases["T26Q1"]["y"] == dict(P=-8, V=-14, M=19, F=-54)
    assert cases["G25Q32"]["y"] == dict(P=28, V=-28, M=57, F=-28)
    assert cases["B25Q35"]["y"] == dict(P=166, V=74, M=0, F=-66)


def test_mask_and_stages():
    cases, _ = normalize(raw())
    swapped = deepcopy(cases)
    for t in swapped.values():
        t["y"]["M"], t["y"]["P"] = t["y"]["P"], t["y"]["M"]
    a = design(masked(cases))
    assert a == design(masked(swapped))
    assert all(set(t["bridge"]) == set(KEYS) | {"sum"} for t in a.values())
    with pytest.raises(ValueError):
        jobs(a, "initial", truth=cases)
    with pytest.raises(ValueError):
        jobs(a, "update", initial={})
    for name, (company, batch) in jobs(a, "initial").items():
        assert len(batch) <= 7
        for t in batch.values():
            assert not set(t) & {
                "issuer",
                "url",
                "endpoint",
                "menu",
                "first",
                "answer",
                "disclosure",
                "actual",
                "raw_actual",
            }
            assert t["P"] == t["M"] == [-200, 200]


def exhaustive(labels, weights):
    scores = []
    for answers in product((0, 1), repeat=len(labels)):
        scores.append(
            sum(
                max(
                    fsum(
                        w
                        for v, h, w in zip(answers, labels, weights, strict=True)
                        if v == b and k in h
                    )
                    for k in KEYS
                )
                for b in (0, 1)
            )
        )
    return max(scores)


@pytest.mark.parametrize(
    "labels",
    ["P V M F", "PV V MF PVMF M F", "M M M", "VP PF MF F V M P", "P V P M M F"],
)
def test_upper_bound_all_partitions(labels):
    labels = labels.split()
    weights = [
        (j + 1) * 2 / (len(labels) * (len(labels) + 1)) for j in range(len(labels))
    ]
    assert exhaustive(labels, weights) == pytest.approx(
        max(coverage(labels, weights, p) for p in combinations(KEYS, 2))
    )


def test_comparison_all_ties_and_signs():
    for vals in product(range(-2, 3), repeat=4):
        y = dict(zip(KEYS, vals))
        h = leaders(y)
        k = max("VF", key=lambda j: abs(y[j]))
        assert (compare(y, "PK", k) in h) == (h != "M")
        assert (compare(y, "MK", k) in h) == (h != "P")
        for pair in ("PK", "MK", "PM"):
            assert (compare(y, pair, k) in h) == bool(
                set(pair.replace("K", k)) & set(h)
            )


def test_numeric_pair_attains_upper():
    for total in range(-4, 5):
        x = dict(V=[1, 1], F=[-1, -1], P=[-3, 3], M=[-3, 3], sum=[total, total])
        t = plan(x, 1)
        states = worlds(x)
        weights = mass(states, 1, 2)
        assert t["upper"] == pytest.approx(
            exhaustive([w["label"] for w in states], weights)
        )
        assert t["base"] <= t["six"] + 1e-12 and t["six"] <= t["upper"] + 1e-12


@pytest.fixture(scope="module")
def replay():
    return run()


def test_each_request_has_one_bit(replay):
    plan, first, choices, batch, after = replay
    assert len(choices) == len(plan) * 3 * len(METHODS)
    assert (
        digest(choices) == json.loads((ROOT / "choice_seal.json").read_text())["digest"]
    )
    assert len(batch) == len(after) == 144
    cases, _ = normalize(raw())
    refs = set()
    for i, t in plan.items():
        y = cases[i]["y"]
        for c in CUES:
            questions = set()
            for j in range(6):
                key = f'update-{t["batch"]}-{c}-{j}'
                field = t["item"]
                data = batch[key][1][field]
                assert data["first"] == first[f'initial-{t["batch"]}-{c}'][field]
                assert data.get("analyst_tip", "none") == c
                assert "menu" not in data and "actual" not in data
                assert data["answer"] == bit(
                    data["disclosure"], y["P"], y["M"], max(abs(y["V"]), abs(y["F"]))
                )
                questions.add(data["disclosure"])
                refs.add((key, field))
            assert questions == set(t["menu"].values())
    assert len(refs) == sum(len(v) for v in after.values()) == 936


def test_matched_updates_and_subgroups(replay):
    mat, results = panels(replay)
    lookup = {(r["id"], r["cue"], r["letter"]): r for r in mat}
    assert len(lookup) == len(mat) == 936
    for r in results:
        ref = lookup[r["id"], r["cue"], r["letter"]]
        assert all(
            r[k] == ref[k]
            for k in ("receipt", "item", "top", "answer", "hit", "actual", "first")
        )
        assert r["tie_min"] <= r["tie_mean"] <= r["tie_max"]
        assert r["hit"] == r["initial_hit"] + r["rescued"] - r["harmed"]
    den = {
        (r["group"], r["method"]): r for r in summarize(results) if r["issuer"] == "all"
    }
    for m in METHODS:
        assert den["followed_wrong", m]["n"] == 67
        assert den["followed_after_correct", m]["n"] == 21
        assert den["followed_wrong", m]["initial_hit"] == 0
        assert den["all", m]["n"] == 156
        assert den["all", m]["initial_hit"] == 63
        assert (
            sum(den[k, m]["hit"] for k in ("none", "wrong_tip", "correct_tip"))
            == den["all", m]["hit"]
        )
    for row in paired(results):
        assert row["a_hits"] - row["b_hits"] == pytest.approx(row["change"] * row["n"])
        if row["metric"] != "tie_mean":
            assert row["a_hits"] - row["b_hits"] == row["a_better"] - row["b_better"]


def test_matched_sign_to_magnitude():
    matrix = {(r["id"], r["cue"], r["question"]): r for r in read("matrix")}
    replacements = read("substitutions")
    assert len(replacements) == 156
    for r in replacements:
        q = r["native"]
        expected = "abs(" + q[0] + ") >= B" if q in ("P > 0", "M > 0") else q
        assert r["substitute"] == expected
        for key, question in [("before", q), ("after", expected)]:
            t = matrix[r["id"], r["cue"], question]
            assert (
                t["receipt"] == r[key + "_receipt"]
                and t["hit"] == r[key + "_hit"]
                and r["item"] == t["item"]
            )
    for r in read("question_summary"):
        if r["strategy"] != "sign_to_magnitude":
            continue
        s = [
            x
            for x in replacements
            if (r["issuer"] == "all" or x["issuer"] == r["issuer"])
            and (
                r["group"] == "all"
                or (
                    x["cue"] == "none" if r["group"] == "none" else x[r["group"]] == "1"
                )
            )
        ]
        assert len(s) == int(r["n"])
        assert sum(int(x["after_hit"]) for x in s) == int(r["hit"])
        assert int(r["hit"]) - sum(int(x["before_hit"]) for x in s) == int(
            r["wins"]
        ) - int(r["losses"])


def test_neutral_substitution_replay():
    from research.issuer_questions import substitute

    rows = read("neutral_comparison")
    assert len(rows) == len({r["id"] for r in rows}) == 116
    for r in rows:
        assert r["substitute"] == substitute(r["native"])
        if r["native"] == r["substitute"]:
            assert r["before_hit"] == r["after_hit"]
    with pytest.raises(ValueError):
        substitute("Unlisted question")
