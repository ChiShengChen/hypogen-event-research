"""Independent finite-world checks plus report-level persistence and concurrency."""

from copy import deepcopy
from itertools import combinations, product
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.joint import (
    Instrument,
    Influence,
    Plan,
    Observation,
    Optimizer,
    moments,
)
from research_app.joint_session import candidates
from research_app.store import Store, encode


def cards(n):
    return [
        dict(
            id=str(i),
            quality=1.0 - 0.1 * (i % 3),
            stance=["bull", "bear", "bull", "wait"][i % 4],
            evidence_ids=["s", str(i % 2)],
        )
        for i in range(n)
    ]


def setup(n=3, **overrides):
    p = Plan(instruments=[Instrument(id=str(i)) for i in range(n)], **overrides)
    return Optimizer(p, cards(n))


def obs(i, result="support", source="q1"):
    return Observation(id=str(i), outcome=result, source=source, note="synthetic")


def test_posterior_factorization_propagates_in_both_directions():
    # P(B|not A)=.5, P(B|A)=.8, hence P(B)=.65
    edges = [Influence(parent="0", child="1", odds_ratio=4)]
    m = setup(edges=edges)
    assert sum(m.prior) == pytest.approx(1)
    assert m.state([])["prior"] == pytest.approx({"0": 0.5, "1": 0.65, "2": 0.5})
    assert m.state([obs(0)])["posterior"] == pytest.approx(
        {"0": 0.8, "1": 0.74, "2": 0.5}
    )
    assert m.state([obs(1)])["posterior"]["0"] == pytest.approx(0.34 / 0.59)
    assert m.state([obs(0, "contradict")])["posterior"]["1"] == pytest.approx(0.56)
    assert setup().state([obs(0)])["posterior"]["1"] == pytest.approx(0.5)
    assert setup(edges=[dict(parent="0", child="1", odds_ratio=0.25)]).state([obs(0)])[
        "posterior"
    ]["1"] == pytest.approx(0.26)
    assert m.state([obs(0), obs(1, source="q2")])["posterior"] == pytest.approx(
        m.state([obs(1, source="q2"), obs(0)])["posterior"]
    )


def test_unknown_and_duplicate_signals():
    m = setup()
    s = m.state([obs(1, "unknown")])
    assert s["prior"] == s["posterior"]
    assert s["spent"] == 0.04 and s["remaining"] == pytest.approx(0.08)
    assert "1" not in [q["id"] for q in s["questions"]]
    with pytest.raises(ValueError):
        m.state([obs(1), obs(0, source=" Q1 ")])
    with pytest.raises(ValueError):
        m.state([obs(1), obs(1, source="Q2")])
    m = Optimizer(Plan(instruments=[Instrument(id="0", availability=1)]), cards(1))
    with pytest.raises(ValueError):
        m.state([obs(0, "unknown")])


@pytest.mark.parametrize(
    "edges",
    [
        [("0", "1"), ("1", "2"), ("2", "0")],
        [("1", "1")],
        [("0", "4")],
        [("1", "0"), ("1", "0")],
    ],
)
def test_reject_bad_links(edges):
    with pytest.raises(ValidationError):
        setup(edges=[dict(parent=i, child=j, odds_ratio=2) for i, j in edges])


def test_validation_and_bounds():
    for attrs in [
        dict(cost=-0.01),
        dict(prior=1.1),
        dict(availability=float("nan")),
        dict(reliability=True),
    ]:
        with pytest.raises(ValidationError):
            Instrument(id="0", **attrs)
    with pytest.raises(ValidationError):
        Plan(instruments=[Instrument(id="a")] * 2)
    with pytest.raises(ValidationError):
        setup(13)
    assert setup(12).state([])["evaluated_sets"] == 299


def test_budget_stop_rejection_and_no_signal():
    assert setup(0).state([])["reason"] == "no_candidates"
    assert setup(budget=0.03).state([])["reason"] == "budget"
    assert setup(1).state([obs(0)])["reason"] == "exhausted"
    m = Optimizer(
        Plan(instruments=[Instrument(id="0", prior=0.01, reliability=0.5, cost=0)]),
        cards(1),
    )
    x = m.state([])
    assert x["reason"] == "no_positive_value" and x["stop"]["decision"] == "abstain"
    m = setup(1, budget=0.04)
    assert m.state([])["next_id"] == "0"
    assert m.state([obs(0)])["remaining"] == 0
    with pytest.raises(ValueError):
        setup(2, budget=0.04).state([obs(0), obs(1, source="q2")])


def test_complementarity_can_change_the_set():
    items = [
        dict(id=str(i), quality=1, stance="bull", evidence_ids=[str(i)])
        for i in range(3)
    ]
    items[1]["evidence_ids"] = ["0"]
    opts = [Instrument(id=str(i), prior=p) for i, p in enumerate([0.85, 0.84, 0.76])]
    m = Optimizer(Plan(instruments=opts, size=2, redundancy=1), items)
    assert m.state([])["stop"]["selected_ids"] == ["0", "2"]


def test_exhaustive_policy_matches_direct_uncompressed_world_table():
    p = Plan(
        instruments=[
            Instrument(id=str(i), prior=b, cost=c, availability=a, reliability=t)
            for i, (b, c, a, t) in enumerate(
                [
                    (0.35, 0.03, 0.8, 0.9),
                    (0.62, 0.07, 1.0, 0.75),
                    (0.43, 0.05, 0.9, 0.65),
                    (0.45, 0.12, 0.88, 0.85),
                ]
            )
        ],
        edges=[
            dict(parent="1", child="0", odds_ratio=4),
            dict(parent="2", child="0", odds_ratio=0.6),
        ],
        depth=2,
        budget=0.13,
    )
    pool = cards(4)
    engine = Optimizer(p, pool)
    worlds = list(product((0, 1), repeat=4))
    masses = []
    for z in worlds:
        odds = 0.35 / 0.65 * (4 if z[1] else 1) * (0.6 if z[2] else 1)
        b = [odds / (1 + odds), 0.62, 0.43, 0.45]
        mass = 1.0
        for bit, v in zip(z, b):
            mass *= v if bit else (1 - v)
        masses.append(mass)
        assert engine.prior[sum(bit << i for i, bit in enumerate(z))] == pytest.approx(
            mass
        )

    def payoff(subset, z):
        hit = [i for i in subset if z[i]]
        u = (
            sum(pool[i]["quality"] for i in hit)
            - 0.8 * (len(subset) - len(hit))
            - 0.05 * len(subset)
        )
        u += 0.4 * bool(hit) + 0.2 * len(set(pool[i]["stance"] for i in hit))
        for i, j in combinations(hit, 2):
            a, b = [set(pool[k]["evidence_ids"]) for k in (i, j)]
            u -= 0.35 * len(a & b) / len(a | b)
        return u

    actions = [
        [payoff(s, z) for z in worlds]
        for k in range(4)
        for s in combinations(range(4), k)
    ]

    def solve(w, available, cash, d):
        val = max(sum(v * f for v, f in zip(w, util)) for util in actions)
        if d:
            for i in available:
                q = p.instruments[i]
                if q.cost > cash + 1e-10:
                    continue
                trial = -q.cost * sum(w)
                for reply in (None, 0, 1):
                    weights = [
                        v
                        * (
                            (1 - q.availability)
                            if reply is None
                            else q.availability
                            * (q.reliability if z[i] == reply else 1 - q.reliability)
                        )
                        for z, v in zip(worlds, w)
                    ]
                    trial += solve(weights, available - {i}, cash - q.cost, d - 1)
                val = max(val, trial)
        return val

    for d in (1, 2):
        assert engine.policy(moments(engine.prior), range(4), p.budget, d)[
            "value"
        ] == pytest.approx(solve(masses, set(range(4)), p.budget, d), abs=1e-10)


@pytest.fixture
def example(tmp_path):
    report = json.loads(Path("docs/guidance-table/scenario-draft.json").read_text())
    store = Store(tmp_path / "joint.db")
    with store.connection() as db:
        db.execute("INSERT INTO runs VALUES ('asml','run','key','{}')")
        db.execute("INSERT INTO revisions VALUES ('asml',1,NULL,?)", (encode(report),))
    return store, report


def test_api_persistence_conflict_and_no_report_writes(example):
    store, report = example
    store.save_child("asml", 1, report)
    url = "/reports/asml/revisions/1/joint"
    client = TestClient(create_app(store, Fixture()))
    old = store.revision("asml", 1)
    d = client.get(url).json()
    assert d["version"] == 0 and len(d["cards"]) == 7 and d["history"] == []
    plan = deepcopy(d["plan"])
    plan["budget"] = 0.04
    plan["depth"] = 2
    a, b = plan["instruments"][:2]
    plan["edges"] = [dict(parent=a["id"], child=b["id"], odds_ratio=3)]
    start = dict(token=d["token"], plan=plan)
    saved = client.post(url + "/plan", json=start)
    assert saved.status_code == 200
    first = saved.json()
    assert client.post(url + "/plan", json=start).status_code == 409
    body = dict(token=first["token"], observation=obs(first["next_id"]).model_dump())
    wrong = deepcopy(body)
    wrong["observation"]["id"] = "bad"
    assert client.post(url + "/observe", json=wrong).status_code == 422
    result = client.post(url + "/observe", json=body).json()
    assert result["version"] == 2 and result["reason"] == "budget"
    assert client.post(url + "/observe", json=body).status_code == 409
    assert (
        client.post(
            url + "/observe", json={**body, "token": result["token"]}
        ).status_code
        == 422
    )
    assert client.get(url + "?version=1").json()["posterior"] == first["posterior"]
    assert client.get(url.replace("/1/", "/2/")).json()["history"] == []
    assert store.revision("asml", 1) == old
    with TestClient(create_app(Store(store.path), Fixture())) as new:
        assert new.get(url).json() == result
        fresh = new.post(url + "/plan", json={**start, "token": result["token"]}).json()
        assert fresh["session"] == 3 and fresh["trace"] == [] and fresh["spent"] == 0
        assert new.get(url + "?version=2").json()["posterior"] == result["posterior"]


def test_branch_scope_and_invalidated_token(example):
    store, report = example
    client = TestClient(create_app(store, Fixture()))
    url = "/reports/asml/revisions/1/joint"
    d = client.get(url).json()
    case = report["stance_cases"][0]["cases"][0]
    branch = dict(
        id="new",
        kind="hypothesis",
        case=case,
        stance_code="bull",
        parent_id="scenario:bull:0",
    )
    with store.connection() as db:
        db.execute(
            "INSERT INTO hypothesis_nodes(report_id,revision,node_id,payload) VALUES('asml',1,'new',?)",
            (encode(branch),),
        )
    assert (
        client.post(
            url + "/plan", json=dict(token=d["token"], plan=d["plan"])
        ).status_code
        == 409
    )
    actual = client.get(url).json()
    assert (
        len(actual["cards"]) == 8
        and actual["cards"][-1]["ancestor"] == actual["cards"][3]["id"]
    )
    report["as_of"] = "2000-01-01T00:00:00Z"
    assert (
        candidates(report, store._hypothesis_nodes(store.revision("asml", 1)))[0] == []
    )


def test_two_steps_can_change_stop_to_ask():
    from research.joint_sets.benchmark import generate

    model = next(m for i, _, m in generate() if i == 65)
    initial = moments(model.prior)
    short = model.policy(initial, range(4), 0.28, 1)
    long = model.policy(initial, range(4), 0.28, 2)
    assert short["action"] == "stop" and long["next_id"] == "2"
    q = long["questions"][2]
    assert q["one_step_net"] < 0 < q["net"]
    assert [(x["outcome"], x["next_id"]) for x in q["outcomes"]] == [
        ("support", "1"),
        ("contradict", None),
    ]


def test_free_uninformative_probe_cannot_displace_useful_check():
    plan = Plan(
        instruments=[Instrument(id="0", availability=0, cost=0), Instrument(id="1")],
        depth=2,
    )
    assert Optimizer(plan, cards(2)).state([])["next_id"] == "1"


def test_asml_end_to_end(tmp_path):
    from research.joint_sets.demo import DEMO_ID, run_demo

    api = TestClient(run_demo(tmp_path / "demo.sqlite"))
    url = f"/reports/{DEMO_ID}/revisions/1/joint"
    assert 'data-tab="joint"' in api.get("/").text
    assert api.get("/workbench-assets/joint.js").status_code == 200
    initial = api.get(url).json()
    ids = [x["id"] for x in initial["cards"]]
    assert initial["next_id"] == ids[6]
    assert all(abs(v - 0.5) < 1e-9 for v in initial["posterior"].values())
    after = api.post(
        url + "/observe",
        json={"token": initial["token"], "observation": obs(ids[6]).model_dump()},
    ).json()
    assert [after["posterior"][ids[j]] for j in [3, 5, 6]] == pytest.approx(
        [0.68, 0.32, 0.8]
    )
    assert after["next_id"] == ids[0] and after["stop"]["selected_ids"] == [
        ids[0],
        ids[3],
        ids[6],
    ]
    last = api.post(
        url + "/observe",
        json={
            "token": after["token"],
            "observation": obs(ids[0], "unknown", "q2").model_dump(),
        },
    ).json()
    assert last["posterior"] == after["posterior"] and last["reason"] == "budget"
