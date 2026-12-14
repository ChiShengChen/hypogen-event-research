"""Regression and finite-domain proofs for the magnitude replication."""

from collections import Counter
import csv
from itertools import product

import pytest

from research.magnitude_transfer import (
    ROOT,
    SOURCE,
    KEYS,
    CUES,
    PRICE,
    read_cases,
    lock,
    jobs,
    run,
    ticks,
)
from research.magnitude_control import decode, controls, tails, fixed_pk
from research.magnitude_bound import rows, alternative, price_bit, read_bit
from research.magnitude_score import collect, compare
from research.revenue_identification import leaders


def test_scope():
    cases, audit = read_cases()
    with SOURCE.open() as f:
        data = list(csv.DictReader(f))
    assert len(data) == 84 and len({r["url"] for r in data}) == 16
    assert all(
        r["url"].startswith(("https://www.nestle.com/", "https://lanxess.com/"))
        for r in data
    )
    assert Counter(r["status"] for r in audit) == dict(ok=77, outside=6, missing=1)
    assert {r["actual"] for r in audit if r["status"] == "outside"} == {"M"}
    assert cases["N2019-1"]["y"] == dict(P=14, V=27, M=55, F=-1)
    assert cases["L2023Q1-1"]["y"]["M"] == 200
    assert cases["L2025Q1-1"]["total"] == 8
    assert cases["N2022-6"]["segment"] == "Nespresso"
    assert leaders(cases["L2026Q3-4"]["y"]) == "PVMF"
    assert ticks("0.0") == 0
    with pytest.raises(ValueError):
        ticks("1.01")


def test_mask_and_reuse():
    plan = lock()
    for _, batch in jobs(plan, "initial")[0].values():
        assert 1 <= len(batch) <= 7
        for r in batch.values():
            assert set(r) <= set(KEYS) | {"sum", "analyst_tip"}
            assert r["P"] == r["M"] == [-200, 200]
    with pytest.raises(ValueError):
        jobs(plan, "initial", truth={})
    with pytest.raises(ValueError):
        jobs(plan, "update", first={})
    for i, t in plan.items():
        assert len(t["menu"]) == 6
        assert set(t["bridge"]) == set(KEYS) | {"sum"}


@pytest.mark.parametrize("s", [-1, 1])
def test_strict_boundary_and_half_ticks(s):
    x = dict(V=[2, 2], F=[0, 0], sum=sorted([2 + s * 4, 2 + s * 6]))
    assert alternative(x) is None
    x["sum"] = sorted([2 + s * 5, 2 + s * 7])
    assert alternative(x) == (s, 5)
    assert price_bit(x, s * 3) and not price_bit(x, s * 2)


def test_bound_all_small_intervals():
    # V, F, P, M and a miscentered sum interval containing the actual allocation.
    for v, f, p, m in product(range(-3, 4), repeat=4):
        y = dict(V=v, F=f, P=p, M=m)
        h = leaders(y)
        b = max(abs(v), abs(f))
        s = sum(y.values())
        for below, above in product(range(3), repeat=2):
            x = dict(V=[v, v], F=[f, f], sum=[s - below, s + above])
            base = fixed_pk(x, abs(p) >= b)
            assert (base in h) == (h != "M")
            answer = price_bit(x, p)
            chosen = read_bit(x, answer)
            if base in h:
                assert chosen in h
            if alternative(x) and not answer:
                assert h == "M"
            if chosen != base:
                assert chosen == "M" and base not in h


def test_closed_grid():
    x = dict(V=[0, 0], F=[0, 0], P=[-1, 1], M=[-1, 1], sum=[0, 0])
    assert decode(x, PRICE, True)["states"] == 3
    assert decode(x, "P > 0", True)["top"] == "P"
    with pytest.raises(ValueError):
        decode(x, PRICE, False)
    with pytest.raises(ValueError):
        decode(x, PRICE)


def test_control_metrics():
    a = list(controls(read_cases()[0]))
    assert all(r["sign_P_hit"] == 1 for r in a)
    assert [
        sum(r[k + "_hit"] for r in a) for k in ["none", "sign", "magnitude", "pk"]
    ] == [65, 67, 73, 72]
    b = list(tails())
    assert len(b) == 83
    assert sum(r["PK"] for r in b) == 72
    assert {r["cohort"] for r in rows()} == {
        "consumer",
        "auto",
        "previous_transfer",
        "new",
        "tail",
    }
    assert all(r["pk_hit"] <= r["hit"] for r in rows())


def test_full_replay():
    cases, _ = read_cases()
    replay = run()
    rs = list(collect(replay))
    assert len(rs) == len(cases) * len(CUES)
    used = set()
    for r in rs:
        y = cases[r["id"]]["y"]
        b = max(abs(y["V"]), abs(y["F"]))
        q = r["native_q"]
        assert r["threshold_q"] == (f"abs({q[0]}) >= B" if q.endswith("> 0") else q)
        assert r["price_q"] == PRICE
        for a in ("native", "threshold", "price"):
            name = r[a + "_call"]
            j = r[a + "_item"]
            obs = replay[3][name][1][j]
            used.add((name, j))
            z = r[a + "_q"]
            factor = next(k for k in "PM" if k in z)
            truth = (
                y[factor] > 0
                if z.endswith("> 0")
                else abs(y[factor]) >= b if ">=" in z else abs(y[factor]) > b
            )
            assert obs["answer"] == truth
            assert obs["disclosure"] == z
            assert r[a + "_hit"] == int(r[a + "_top"] in leaders(y))
        if not r["changed"]:
            assert r["native_call"] == r["threshold_call"]
        if r["threshold_q"] == PRICE:
            assert r["threshold_call"] == r["price_call"]
    assert len(used) == len(replay[4]) == sum(len(z[1]) for z in replay[3].values())
    for control in ["native", "price"]:
        record = compare("all", rs, control)
        assert (
            record["wins"] - record["losses"] == record["threshold"] - record[control]
        )
        assert record["n"] == 231 and record["sources"] == 77 and record["years"] == 8
        assert record["low_pp"] <= record["delta_pp"] <= record["high_pp"]


def test_bootstrap_keeps_entire_year():
    # The three rows in one year can never be split by a year-cluster bootstrap.
    toy = [
        dict(
            year=y,
            id=str(j),
            initial_hit=0,
            native_hit=0,
            threshold_hit=int(y == "a"),
            price_hit=0,
            changed=1,
        )
        for j, y in enumerate("aaab")
    ]
    r = compare("all", toy, "native")
    assert (r["delta_pp"], r["low_pp"], r["high_pp"]) == (75, 0, 100)


def test_exploratory_grid_remains_separate():
    from research.magnitude_tail import extreme, run_tail

    main, _ = read_cases()
    extra = extreme()
    assert set(main).isdisjoint(extra)
    assert {leaders(r["y"]) for r in extra.values()} == {"M"}
    rs = run_tail()
    assert len(rs) == 18
    assert [
        sum(r[k + "_hit"] for r in rs) for k in ("native", "threshold", "price")
    ] == [10, 13, 12]


def test_archived_counts_and_unchanged_prompts():
    import json
    from research.magnitude_tail import EXTRA

    for folder, n, items in [(ROOT, 161, 507), (EXTRA, 28, 45)]:
        receipts = {
            p.stem: json.loads(p.read_text()) for p in (folder / "calls").glob("*.json")
        }
        assert len(receipts) == n
        assert (
            sum(
                len(r["result"]) for k, r in receipts.items() if k.startswith("update-")
            )
            == items
        )
        assert {r["model"] for r in receipts.values()} == {"gpt-6.2-astra"}
        journal = [
            json.loads(s) for s in (folder / "ledger.jsonl").read_text().splitlines()
        ]
        assert Counter(s["key"] for s in journal if "seconds" in s) == Counter(
            list(receipts)
        )
    rs = list(collect(run()))
    assert [
        sum(r[k + "_hit"] for r in rs) for k in ("native", "threshold", "price")
    ] == [128, 217, 211]
    for part, expected in [("VF", 81), ("PM", 3)]:
        assert (
            sum(
                r["threshold_hit"] - r["native_hit"]
                for r in rs
                if len(r["actual"]) == 1 and r["actual"] in part
            )
            == expected
        )


def test_report_has_all_inputs_and_no_external_scripts():
    import json
    from xml.etree import ElementTree as ET
    from research.magnitude_report import build

    build()
    page = (ROOT / "report.html").read_text()
    assert "<script src" not in page
    records = json.loads(page.split("const data=")[1].split(";\nconst byId=")[0])
    assert len(records) == len({(r["id"], r["cue"]) for r in records}) == 231
    assert all(r["id"] == r["src"]["id"] for r in records)
    assert ET.parse(ROOT / "results.svg").getroot().attrib["viewBox"] == "0 0 932 584"
