"""Offline source, prompt, decision rule, and outcome checks."""

import csv
from decimal import Decimal as D
from itertools import product
from collections import Counter
import json
import numpy as np
import pytest
from research import evidence_queries as q
from research import evidence_experiment as e
from research import evidence_score as s


def read(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def test_raw_cells_and_signs():
    def key(r):
        return r["issuer"], r["year"], r["region"]

    raw = read(e.ROOT / "source_cells.csv")
    bench = {key(r): r for r in read(e.SRC)}
    assert len(bench) == len(raw) == len({key(r) for r in raw}) == 113
    assert len({r["url"] for r in bench.values()}) == 24
    for r in raw:
        z = bench[key(r)]
        y = int(r["year"])
        c = r["issuer"]
        ns = [
            D(x.replace("—", "0").replace("(", "-").replace(")", ""))
            for x in r["values_as_printed"].split()
        ]
        cols = dict(
            CL=[-2, 2 if y < 2024 else 3, -1, 0 if y < 2024 else 1],
            PEP=[-1, -2, 1, 0],
            DOW=[0, 2, 1, 4 if y in (2020, 2025) else 3],
            KO=[1, 0, 2, 4],
        )[c]
        assert [ns[i] for i in cols] == [
            D(z[l]) for l in ("P", "V", "fx_as_printed", "published_change")
        ]
        assert D(z["F"]) == ns[cols[2]] * (-1 if c == "PEP" else 1)
        assert z["url"].startswith("https://www.sec.gov/Archives/edgar/data/")
        assert z["period"] == ("Q4" if c == "CL" else "FY")
    assert Counter(r["issuer"] for r in raw) == {
        "PEP": 41,
        "DOW": 24,
        "CL": 24,
        "KO": 24,
    }


@pytest.fixture(scope="module")
def sealed():
    return e.inputs()


def test_design_and_packet_provenance(sealed):
    design, packets = sealed
    assert len(packets) == 144 and len(design) == 24
    hidden = {r["id"]: dict(zip(q.KEYS, r["x"])) for r in e.sources()}
    counts = Counter()
    for batch, items in design.items():
        base = packets[batch + "-first"]
        assert base == packets[batch + "-repeat"]
        for arm in e.ARMS:
            p = packets[batch + "-" + arm]
            intro, body = p["prompt"].splitlines()
            if arm != "rephrase":
                assert intro == base["prompt"].splitlines()[0]
            if arm in ("repeat", "rephrase"):
                assert body == base["prompt"].splitlines()[1]
            data = json.loads(body)
            assert set(data) == set(items)
            for key, r in items.items():
                v = q.View(**r["view"])
                z = data[key]
                if arm == "first":
                    counts[v.known] += 1
                truth = hidden[r["id"]]
                assert z["known"] == {v.known: truth[v.known]}
                assert set(z) == {"known", "total", "check"}
                assert z["total"] == [
                    sum(truth.values()) + sgn * v.scale for sgn in [-1, 1]
                ]
                rule = z["check"]
                assert set(rule) == {"factor", "absolute", "threshold", "answer"}
                value = truth[rule["factor"]]
                assert rule["answer"] == (
                    (abs(value) if rule["absolute"] else value) >= rule["threshold"]
                )
                if arm in ("sign", "magnitude", "selected"):
                    assert rule["factor"] == v.target != v.known
    assert sorted(counts.values()) == [37, 38, 38]


def test_small_grid_support_and_ranking():
    # Compare vectorized prefix sums with a direct loop over every split.
    for known, target in [("P", "F"), ("V", "P"), ("F", "V")]:
        for k, c in product([-3, 0, 2], [-4, 0, 1, 3, 4]):
            v = q.View(known, k, target, c, 1, 4)
            grid = [
                p
                for p in product(range(-4, 5), repeat=3)
                if p[q.KEYS.index(known)] == k and abs(sum(p) - c) <= 1
            ]
            x = q.support(v)
            assert set(map(tuple, x)) == set(grid)
            w = np.array([np.exp(-sum(a * a for a in p) / 50) for p in grid])
            w /= w.sum()
            mask = np.array([[abs(z) == max(map(abs, p)) for z in p] for p in grid])
            scores = []
            for absolute in (False, True):
                for t in range(-4, 5):
                    check = q.Test(target, absolute, t)
                    branch = np.array([e.lookup(check, p) for p in grid])
                    if branch.all() or not branch.any():
                        continue
                    right = cert = 0.0
                    for side in (branch, ~branch):
                        right += np.max(w[side] @ mask[side])
                        if mask[side].all(axis=0).any():
                            cert += w[side].sum()
                    scores.append(
                        (
                            (
                                *np.round(
                                    [
                                        right,
                                        cert,
                                        min(w[branch].sum(), w[~branch].sum()),
                                    ],
                                    12,
                                ),
                                not absolute,
                                -t,
                            ),
                            check,
                        )
                    )
            if scores:
                assert q.select(v) == max(scores, key=lambda p: p[0])[1]


def test_exceptions_and_tie_sets():
    with pytest.raises(ValueError):
        q.support(q.View("P", 0, "P", 0, 1, 4))
    with pytest.raises(ValueError):
        q.support(q.View("P", 0, "V", 15, 1, 4))
    v = q.View("F", 0, "P", 0, 1, 5)
    stats = q.summarize(v, np.array([[2, -2, 0], [3, -2, 0]]))
    assert stats["certain"] == "P" and stats["possible"] == "PV"
    assert q.select(q.View("F", 4, "P", 13, 1, 4)) == q.Test("F", False, 0)


def test_same_observation_same_query():
    x = [-1, 5, -2]
    y = [-1, -2, 5]

    def layout(values):
        return e.layout([dict(id="ID", issuer="X", year="2024", scale=1, x=values)])

    assert layout(x) == layout(y)


def test_malformed_receipts(sealed):
    key, packet = next(iter(sealed[1].items()))
    z = dict(
        model=e.MODEL,
        key=key,
        packet=e.digest(packet),
        result={
            k: dict(top="F", guaranteed=False) for k in packet["schema"]["required"]
        },
    )
    assert e.validate(z, key, packet)
    for field, bad in [("model", "other"), ("packet", "stale"), ("key", "different")]:
        with pytest.raises(ValueError):
            e.validate({**z, field: bad}, key, packet)
    z["result"]["Q1"]["top"] = "PV"
    with pytest.raises(ValueError):
        e.validate(z, key, packet)


@pytest.fixture(scope="module")
def scored():
    return s.cases()


def test_every_counterexample_and_guarantee(scored):
    data, usage = scored
    assert len(data) == 678 and len(usage) == 144
    assert len({(r["id"], r["method"]) for r in data}) == 678
    for r in data:
        w = json.loads(r["counterexample"])
        assert r["hit"] == int(r["top"] in r["actual"])
        assert r["robust"] == int(r["top"] in r["certain"])
        assert r["hit"] <= r["audited_hit"]
        assert r["unsupported"] == int(r["claim"] and not r["robust"])
        if r["robust"]:
            assert not w and r["hit"]
        else:
            assert len(w) == 3 and max(map(abs, w)) <= r["scale"] * 100
            assert w[q.KEYS.index(r["known"])] == r["value"]
            assert abs(sum(w) - r["center"]) <= r["scale"]
            x = w[q.KEYS.index(r["test_factor"])]
            assert ((abs(x) if r["absolute"] else x) >= r["threshold"]) == r["yes"]
            assert abs(w[q.KEYS.index(r["top"])]) < max(map(abs, w))


def test_independent_join_and_cluster_weights(scored, sealed):
    data, usage = scored
    design, _ = sealed
    counts = Counter()
    truth = {r["id"]: r["x"] for r in e.sources()}
    for line in (e.ROOT / "responses.jsonl").read_text().splitlines():
        receipt = json.loads(line)
        batch, a = receipt["key"].rsplit("-", 1)
        for key, ans in receipt["result"].items():
            x = truth[design[batch][key]["id"]]
            counts[a] += int(abs(x[q.KEYS.index(ans["top"])]) == max(map(abs, x)))
    by = {(r["group"], r["method"]): r for r in s.totals(data)}
    assert counts == {a: by["all", a]["hit"] for a in e.ARMS}
    assert [by["all", a]["cover"] for a in e.ARMS] == [0, 0, 0, 11, 7, 30]
    assert [by["all", a]["program_hit"] for a in e.ARMS] == [96, 96, 96, 91, 94, 106]
    assert all(z["batches"] == 24 and z["rows"] == 113 for z in s.costs(usage))
    for p in s.comparison(data):
        a, b = p["a"], p["b"]
        assert counts[a] - counts[b] == p["better"] - p["worse"]
        assert sum(p[k] for k in ("better", "worse", "same")) == 113
        assert p["macro"] == pytest.approx(
            np.mean(
                [(by[f, a]["hit"] - by[f, b]["hit"]) / by[f, a]["n"] for f in s.FIRMS]
            ),
            abs=1e-8,
        )


def test_sensitivity_orders_and_complements(scored):
    from research.evidence_sensitivity import replay, summarize, ORDERS

    data = list(replay())
    lookup = {(z["id"], z["method"]): z for z in scored[0]}
    assert all(z["PVF"] == lookup[z["id"], z["method"]]["program_hit"] for z in data)
    totals = {z["method"]: z for z in summarize(data) if z["group"] == "all"}
    assert totals["first"]["tied"] == 63
    assert totals["first"]["uniform_order"] == 75.5
    assert totals["selected"]["wrong"] == 5
    assert totals["selected"]["contradiction"] == 0
    assert totals["selected"]["error_10pct"] == pytest.approx(95.9)
    assert all(totals["selected"][o] == 106 for o in ORDERS)


def test_ko_worked_example(sealed):
    items = sealed[0]["KO-2024"]
    example = next(v for v in items.values() if v["id"] == "KO-2024-EMEA")
    v = q.View(**example["view"])
    assert (v.known, v.value, v.center, v.target) == ("V", -1, 0, "P")
    x = q.support(v)
    assert q.select(v) == q.Test("P", False, 1)
    assert q.summarize(v, x[x[:, 0] >= 1])["certain"] == "P"
    assert q.summarize(v, x[x[:, 0] >= 0])["certain"] == ""


def test_stored_svg():
    from research.evidence_report import render
    from xml.etree import ElementTree

    img = render()
    assert img == (e.ROOT / "results.svg").read_text()
    assert ElementTree.fromstring(img).tag.endswith("svg")


def test_routing_no_leakage_and_replay(scored, sealed):
    from research.evidence_followup import build
    from research.evidence_routing_score import routed, breakdown

    plans, design, extra = build()
    assert len(extra) == 24 and len(plans) == 113
    data, _ = scored
    initial = {r["id"]: r for r in data if r["method"] == "first"}
    for g, items in design.items():
        prompt = extra[g + "-routed"]["prompt"]
        for key, v in items.items():
            old = initial[v["id"]]
            arm = plans[v["id"]]
            assert arm == (
                "magnitude" if old["program"] == old["known"] else "selected"
            )
            plan = sealed[1][g + "-" + arm]["prompt"]
            assert prompt.splitlines()[0] == plan.splitlines()[0]
            assert (
                json.loads(prompt.splitlines()[-1])[key]
                == json.loads(plan.splitlines()[-1])[key]
            )
    rows, usage = routed(data)
    assert len(rows) == 113 and len(usage) == 24
    table = {(r["group"], r["method"]): r for r in breakdown(data + rows)}
    assert table["known_wins", "selected"]["hit"] == 23
    assert table["known_loses", "selected"]["hit"] == 62
    assert table["known_wins", "magnitude"]["hit"] == 44
    assert table["known_loses", "magnitude"]["hit"] == 46
    for a in (*e.ARMS, "routed"):
        for key in ("n", "hit", "cover", "unsupported"):
            assert (
                sum(table[g, a][key] for g in ("known_wins", "known_loses"))
                == table["all", a][key]
            )
