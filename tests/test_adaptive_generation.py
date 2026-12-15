"""Exercise both production routes with recorded responses and zero live requests."""

import asyncio
from copy import deepcopy
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from benchmarks import fresh_generation_trial
from research.adaptive_generation.replay import Replay, event_for, read, run
from research_app.adapters import LinkedFixture, ScenarioCodex, ScenarioLive, V16_EXTRA, configured_adapter, with_generation
from research_app.api import create_app
from research_app.joint import Instrument, Optimizer, Plan
from research_app.joint_session import evaluate
from research_app.mcp_server import create_server
from research_app.store import Store


@pytest.fixture
def setup(tmp_path):
    db = Store(tmp_path / "test.db")
    engine = Replay(read("outputs.json")["D04"]["A"])
    return db, engine, TestClient(create_app(db, engine)), event_for("D04").model_dump(mode="json")


@pytest.mark.parametrize("mode,cls", [("live", ScenarioLive), ("codex", ScenarioCodex)])
def test_config_is_reversible_and_does_not_mutate_a_shared_engine(monkeypatch, mode, cls):
    monkeypatch.setenv("RESEARCH_MODE", mode)
    monkeypatch.delenv("RESEARCH_HYPOTHESIS_VERSION", raising=False)
    original = configured_adapter()
    assert isinstance(original, cls) and original.identity["prompt_version"] == 12
    monkeypatch.setenv("RESEARCH_HYPOTHESIS_VERSION", "v16")
    active = configured_adapter()
    assert active.identity == dict(original.identity, prompt_version=16)
    assert active.hypothesis_extension == original.hypothesis_extension + "\n" + V16_EXTRA
    assert with_generation(active, "v16").hypothesis_extension == active.hypothesis_extension
    reset = with_generation(active, "v12")
    assert reset.identity == original.identity and reset.hypothesis_extension == original.hypothesis_extension
    assert active.prompt_version == 16 and original.prompt_version == 12
    monkeypatch.setenv("RESEARCH_HYPOTHESIS_VERSION", "typo")
    with pytest.raises(ValueError):
        configured_adapter()


def test_legacy_cache_hit_version_isolation_and_override(setup):
    db, engine, client, payload = setup
    assert client.get("/workbench/config").json()["generation"] == "v12"
    old = client.post("/events", json=payload).json()
    assert client.post("/events?generation=v12", json=payload).json() == old
    new = client.post("/events?generation=v16", json=payload).json()
    assert new["report_id"] != old["report_id"]
    assert client.post("/events?generation=typo", json=payload).status_code == 422
    assert client.post("/events", json=payload).json() == old
    default16 = TestClient(create_app(db, with_generation(engine, "v16")))
    assert default16.get("/workbench/config").json()["generation"] == "v16"
    assert default16.post("/events", json=payload).json() == new
    assert default16.post("/events?generation=v12", json=payload).json() == old
    assert len(engine.calls) == 2
    (prompt, data), (alternate, same_data) = engine.calls
    assert data == same_data and alternate == prompt + "\n" + V16_EXTRA
    for result, method in ((old, "cross_field_source_order"), (new, "joint_prior")):
        report = db.revision(result["report_id"], 1)
        shortlist = report["hypothesis_shortlist"]
        assert shortlist["selection_method"] == method
        _, view = evaluate(report, [])
        if method == "joint_prior":
            assert view["stop"]["selected_ids"] == shortlist["selected_ids"]
            assert len(shortlist["source_order_ids"]) == 2
            assert all("changed_ids" in q for q in view["questions"])
            assert "聯合效用" in report["markdown"]
        else:
            assert "source_order_ids" not in shortlist and "can_regenerate" not in view
            assert all("changed_ids" not in q for q in view["questions"])
            assert "依原稿欄位順序" in report["markdown"]
    fixture = TestClient(create_app(db, LinkedFixture()))
    assert fixture.get("/workbench/config").json()["generation"] is None
    assert fixture.post("/events?generation=v16", json=payload).status_code == 422


def test_mcp_profile_round_trip(setup):
    db, engine, _, payload = setup
    server = create_server(db, engine)
    for generation in ("v12", "v16"):
        _, result = asyncio.run(server.call_tool("report_create", {
            "event": payload, "request_id": uuid4().hex, "generation": generation,
        }))
        assert result["report"]["adapter"]["prompt_version"] == int(generation[1:])
    assert len(engine.calls) == 2


def joint(client, payload, generation="v16"):
    result = client.post("/events?generation=" + generation, json=payload).json()
    path = f'/reports/{result["report_id"]}/revisions/1/joint'
    return path, client.get(path).json()


def observe(client, path, state, outcome):
    assert state["action"] == "ask"
    obs = dict(id=state["next_id"], outcome=outcome, source=state["next_id"], note="private analyst note")
    result = client.post(path + "/observe", json=dict(token=state["token"], observation=obs))
    assert result.status_code == 200
    return result.json()


@pytest.mark.parametrize("version,outcome,limit", [
    ("v12", "contradict", False), ("v16", "support", False),
    ("v16", "unknown", False), ("v16", "contradict", True),
])
def test_partial_unknown_or_nonadaptive_does_not_trigger_generation(setup, version, outcome, limit):
    _, engine, client, payload = setup
    path, view = joint(client, payload, version)
    if limit:
        plan = deepcopy(view["plan"])
        plan["instruments"].pop()
        view = client.post(path + "/plan", json=dict(token=view["token"], plan=plan)).json()
        assert view["inactive"]
    while view["action"] == "ask":
        view = observe(client, path, view, outcome)
    assert not view.get("can_regenerate")
    assert client.post(path + "/regenerate", json=dict(token=view["token"])).status_code == 422
    assert len(engine.calls) == 1


def test_every_candidate_contradicted_new_revision_once_with_no_notes(setup):
    db, engine, client, payload = setup
    path, first = joint(client, payload)
    original = db.revision(first["report_id"], 1)
    second = observe(client, path, first, "contradict")
    assert not second["can_regenerate"]
    last = observe(client, path, second, "contradict")
    assert last["can_regenerate"] and len(engine.calls) == 1
    assert client.post(path + "/regenerate", json=dict(token=second["token"])).status_code == 409
    assert len(engine.calls) == 1
    engine.rows = read("outputs.json")["D04"]["B"]
    response = client.post(path + "/regenerate", json=dict(token=last["token"]))
    assert response.status_code == 200 and response.json()["revision"] == 2
    assert client.post(path + "/regenerate", json=dict(token=last["token"])).status_code == 409
    assert len(engine.calls) == 2
    context = engine.calls[-1][1]
    assert "private analyst note" not in json.dumps(context)
    assert len(context["rejected_proposals"]) == 2 and context["evidence"] == engine.calls[0][1]["evidence"]
    child = db.revision(first["report_id"], 2)
    assert child["parent_revision"] == 1 and child["regeneration"]["joint_version"] == 2
    assert child["hypotheses"] != original["hypotheses"]
    assert child["evidence"] == original["evidence"] and db.revision(first["report_id"], 1) == original


def test_repeated_output_is_not_published(setup):
    db, engine, client, payload = setup
    path, view = joint(client, payload)
    for _ in range(2):
        view = observe(client, path, view, "contradict")
    assert client.post(path + "/regenerate", json=dict(token=view["token"])).status_code == 502
    assert len(engine.calls) == 2 and db.find_reports("", 1)[0]["revision"] == 1


def test_runtime_seals_still_include_new_app_modules(tmp_path, monkeypatch):
    original = fresh_generation_trial.sealed_files()
    assert len(original) == 45
    runtime = fresh_generation_trial.runtime_files(1, "original", "original")
    assert set(runtime) >= set(original) | {"research_app/joint_cards.py", "research_app/joint_session.py"}
    monkeypatch.setattr(fresh_generation_trial, "REPO", tmp_path)
    (tmp_path / "research_app").mkdir()
    (tmp_path / "research_app/another.py").touch()
    assert fresh_generation_trial.sealed_files() == original
    assert "research_app/another.py" in fresh_generation_trial.runtime_files(1, "original", "original")


def test_preregistered_scores_and_selection_replay():
    assert run() == read("results.json")


def test_disagreement_breaks_exact_tie_but_cannot_override_higher_net_value():
    cards = [dict(id=str(i), quality=q, stance=s, evidence_ids=["s"]) for i, (q, s) in
             enumerate([(0.57, "bull"), (0.57, "bull"), (1, "bear")])]
    # Gross gains 0.19170 and 0.22725. Equalize their net values at 0.15170.
    plan = Plan(instruments=[Instrument(id=str(i), cost=c) for i, c in enumerate([0.04, 0.04, 0.07555])])
    original = Optimizer(plan, cards).state([])
    alternative = Optimizer(plan, cards, prefer_disagreement=True).state([])
    assert original["next_id"] == "0" and alternative["next_id"] == "2"
    assert original["value"] == pytest.approx(alternative["value"])
    assert alternative["questions"][2]["changed_ids"] == ["0", "2"]
    plan.instruments[2].cost += 0.001
    assert Optimizer(plan, cards, prefer_disagreement=True).state([])["next_id"] == "0"


def test_concurrent_change_during_regeneration_cannot_publish(setup, monkeypatch):
    db, engine, client, payload = setup
    path, view = joint(client, payload)
    for _ in range(2):
        view = observe(client, path, view, "contradict")
    engine.rows = read("outputs.json")["D04"]["B"]
    generate = engine._generate

    def change_plan(*args):
        ret = client.post(path + "/plan", json=dict(token=view["token"], plan=view["plan"]))
        assert ret.status_code == 200
        return generate(*args)

    monkeypatch.setattr(engine, "_generate", change_plan)
    assert client.post(path + "/regenerate", json=dict(token=view["token"])).status_code == 409
    assert len(engine.calls) == 2 and db.find_reports("", 1)[0]["revision"] == 1
