"""API contract and parity at the boundary between the research app and Desk."""

import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from research_app import analyst_core as core, analyst_numbers, analyst_v3
from research_app.api import create_app
from research_app.desk import server, workflow
from research_app.desk.examples import example


def case(budget=3):
    sub = example()
    return {**sub["data"], "catalog": sub["catalog"], "budget": budget}


@pytest.fixture(scope="module")
def research():
    with TestClient(create_app()) as client:
        yield client


@pytest.fixture
def desk(tmp_path):
    folder = tmp_path / "pilot"
    server.initialize(folder)
    keys = json.loads((folder / "onboarding.json").read_text())
    config = server.Settings.model_validate_json((folder / "settings.json").read_text())
    app = server.create_app(config, folder / "desk.sqlite3")
    with TestClient(app, base_url="http://127.0.0.1") as client:
        yield client, {k: {"Authorization": f"Bearer {v}"} for k, v in keys.items()}


@pytest.mark.parametrize("budget", [0, 1, 2, 3, 5])
def test_api_desk_preview_and_sealed_record_agree(research, desk, budget):
    payload = case(budget)
    output = research.post(core.PATH, json=payload)
    assert output.status_code == 200
    assert output.headers["cache-control"] == "no-store"
    result = output.json()
    assert result["schema_id"] == "hypogen.analyst.v1"
    assert result["annual"] == analyst_numbers.forecast(analyst_numbers.Packet(**payload["packet"]))
    assert result["research"]["v6_shadow"]["published"] is False
    steps = result["research"]["rechecks"]
    fields = ["gross_pct", "below_delta_m", "volume_ratio"][:budget]
    assert [step["field"] for step in steps] == fields
    assert [e["field"] for e in result["driverEvidence"]] == fields
    if steps:
        assert steps[-1]["after_eps"] == result["singleQuarter"]["v3"]["eps"]
    client, keys = desk
    client.headers.update(keys["analyst"])
    assert client.post(core.PATH, json=payload).json() == result
    sub = {**example(), "request_id": "core-integration", "budget": budget}
    draft = client.post("/api/preview", json=sub).json()
    assert client.get("/api/records").json() == []
    sealed = client.post("/api/records", json=sub,
                         headers={"x-preview-digest": draft["preview_digest"]}).json()
    assert sealed["report"] == draft["report"] == {
        **result["singleQuarter"], **result["research"], "core_schema": core.VERSION,
        "hypotheses": result["annual"]["hypotheses"],
    }


def test_role_source_and_no_workspace_access(desk):
    client, keys = desk
    assert client.post(core.PATH, json={}).status_code == 401
    for role in ("reader", "reviewer"):
        assert client.post(core.PATH, json=case(), headers=keys[role]).status_code == 403
    payload = case(0)
    payload["catalog"][0]["source"] = "https://untrusted.example/data"
    assert client.post(core.PATH, json=payload, headers=keys["analyst"]).status_code == 422
    payload = case()
    payload["packet"]["market"] = {"source": "https://untrusted.example/market", "closes": {}}
    assert client.post(core.PATH, json=payload, headers=keys["analyst"]).status_code == 422


@pytest.mark.parametrize("extra", [
    {"history": []}, {"actual": {}}, {"review": {}}, {"budget": True},
    {"budget": 6}, {"request_id": "never-forwarded"}, {"intake_csv": "private"},
])
def test_no_outcomes_or_workflow_on_wire(research, extra):
    assert research.post(core.PATH, json=case() | extra).status_code == 422


def test_validate_entire_catalog_even_at_zero_budget(research):
    payload = case(0)
    payload["evidence"] = payload["catalog"][:1]
    assert research.post(core.PATH, json=payload).status_code == 422
    for key, value in [("obtained", "2025-10-31"), ("code", "0002"), ("period", "2025Q4")]:
        payload = case(0)
        payload["catalog"][-1][key] = value
        assert research.post(core.PATH, json=payload).status_code == 422


def test_prices_never_influence_operating_forecast(research):
    payload = case()
    plain = research.post(core.PATH, json=payload).json()
    payload["packet"]["market"] = {
        "source": "https://example.org/prices", "closes": {"2025-08": 100}
    }
    valued = research.post(core.PATH, json=payload).json()
    assert valued["annual"]["packet"]["market"] is not None
    assert valued["singleQuarter"] == plain["singleQuarter"]
    assert valued["research"] == plain["research"]


def test_history_only_in_trusted_call(research):
    private = analyst_v3.Feedback("0001", "合成材料", "2025Q2",
                                  date(2025, 8, 1), 2, True, 0.1)
    sub = workflow.Submission(**example(), request_id="local-feedback")
    calibrated = workflow.generate(sub, [private])
    assert calibrated["weights"]["issuer_n"] == 1
    assert research.post(core.PATH, json=case()).json()["singleQuarter"]["weights"]["global_n"] == 0


def test_pricing_policy_applies_to_stateless_request(desk, research):
    client, keys = desk
    body = case(0)
    body["packet"]["as_of"] = "2025-09-30"
    inputs = {
        "code": "0001", "as_of": "2025-09-30", "source": "https://untrusted.example/price",
        "locator": "synthetic quote", "close": 123, "comparable": True, "history_pe": {},
    }
    body["pricing"] = inputs
    assert research.post(core.PATH, json=body).status_code == 200
    assert client.post(core.PATH, json=body, headers=keys["analyst"]).status_code == 422
    inputs["source"] = "https://example.org/price"
    reply = client.post(core.PATH, json=body, headers=keys["analyst"])
    assert reply.status_code == 200
    assert reply.json() == research.post(core.PATH, json=body).json()
    for key, val in (("code", "9999"), ("as_of", "2025-10-31"), ("future_price", 123)):
        assert research.post(core.PATH, json=body | {"pricing": inputs | {key: val}}).status_code == 422


@pytest.mark.parametrize("item", ["consensus", "event", "link"])
def test_desk_rejects_unapproved_extra_sources(desk, item):
    from research_app.desk.examples import integrated_example

    client, keys = desk
    raw = integrated_example()["submission"]
    options = raw["research_options"]
    receipt = {"consensus":options["consensus"], "event":options["chain"]["event"],
               "link":options["chain"]["links"][0]}[item]
    receipt["source"] = "https://untrusted.example/report"
    payload = {**raw["data"], "research_options":options}
    assert client.post(core.PATH, json=payload, headers=keys["analyst"]).status_code == 422
    assert client.post("/api/preview", json={**raw,"request_id":"advanced-sources-15"},
                       headers=keys["analyst"]).status_code == 422


def test_reaction_separate_role_and_source_checks(research, desk):
    from research_app.desk.examples import reaction_example
    payload = reaction_example()
    client, keys = desk
    path = core.reaction.PATH
    expected = research.post(path, json=payload)
    assert expected.status_code == 200
    assert expected.headers["cache-control"] == "no-store"
    assert research.post(core.PATH, json=payload).status_code == 422
    assert research.post(path, json=case()).status_code == 422
    assert client.post(path, json=payload).status_code == 401
    for role in ("reader", "reviewer"):
        assert client.post(path, json=payload, headers=keys[role]).status_code == 403
    client.headers.update(keys["analyst"])
    assert client.post(path, json=payload).json() == expected.json()
    for field in ("source", "market_source"):
        assert client.post(path, json=payload | {field: "https://untrusted.example/x"}).status_code == 422
    payload["prior"]["source"] = "https://untrusted.example/eps"
    assert client.post(path, json=payload).status_code == 422
    assert client.get("/api/records").json() == []


def test_market_snapshot_visibility_and_desk_authorization(desk, research):
    from research_app.desk.examples import integrated_example

    client, keys = desk
    sub = integrated_example()["submission"]
    payload = {**sub["data"], **{k:sub[k] for k in ("research_options","pricing","query_cost","budget")}}
    expected = research.post(core.PATH, json=payload)
    assert expected.status_code == 200
    assert client.post(core.PATH, json=payload, headers=keys["reader"]).status_code == 403
    client.headers.update(keys["analyst"])
    assert client.post(core.PATH, json=payload).json() == expected.json()
    market = payload["research_options"]["market"]
    market["source"] = "https://untrusted.example/market"
    assert client.post(core.PATH, json=payload).status_code == 422
    market["obtained"] = "2026-10-01"
    assert research.post(core.PATH, json=payload).status_code == 422
