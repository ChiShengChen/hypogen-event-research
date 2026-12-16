"""V25 invariants. Direct evidence and accounting must not certify each other."""

import asyncio
import json
from copy import deepcopy
from datetime import date, timedelta
from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pydantic import ValidationError

from research.industry.forecast.v24 import study as old
from research.industry.forecast.v25 import audit, study
from research_app import causal_graph as graph
from research_app import causal_model as model
from research_app import causal_session as session
from research_app.adapters import AdapterError, Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store


def raw():
    return study.gpu().model_dump(mode="json")


def observed(p, n, v):
    return study.observation(p, n, v)


def state(result, key):
    return next(n for n in result["nodes"] if n["id"] == key)


@pytest.mark.parametrize(
    "change", ["self", "cycle", "duplicate", "missing", "no_rival", "cross", "disconnected", "oversize"]
)
def test_graph_validation(change):
    nodes = raw()["graph"]["nodes"]
    if change == "self":
        nodes[0]["parents"] = ["fit"]
    if change == "cycle":
        nodes[0]["parents"] = ["migration"]
    if change == "duplicate":
        nodes[1]["id"] = "fit"
    if change == "missing":
        nodes[2]["parents"] = ["not_found"]
    if change == "no_rival":
        nodes.pop()
    if change == "cross":
        nodes[-1]["parents"] = ["fit"]
    if change == "disconnected":
        for n in nodes:
            n["parents"] = []
    if change == "oversize":
        nodes.extend(nodes[:3])
    with pytest.raises(ValidationError):
        graph.Graph(nodes=nodes)


def test_review_and_counterexample_reproduce():
    r = study.run()
    assert r == json.loads((study.HERE / "results.json").read_text(encoding="utf-8"))
    assert len(r["archives"]) == 6
    assert [n["id"] for n in r["archives"][0]["graph"]["nodes"]] == [
        "fit",
        "cost",
        "price",
        "expense",
        "rival",
    ]
    assert [n["id"] for n in r["archives"][1]["graph"]["nodes"]] == [
        "fit",
        "cost",
        "migration",
        "net",
        "rival",
    ]
    assert [n["id"] for n in r["archives"][3]["graph"]["nodes"]] == [
        "qualified",
        "allocation",
        "recognition",
        "rival",
    ]
    assert r["supplier"]["result"]["scenarios"]["thesis"]["eps"]["revised"] == "0.6456"
    x = r["gpu"]
    assert x["frozen"]["scenarios"]["thesis"]["revenue"]["revised"] == "8550"
    assert x["frozen"]["attribution"] == {
        "delta": "-0.68",
        "parts": {"volume": "-0.32", "price": "-0.36", "expense": "0", "unit_cost": "0", "other": "0"},
    }
    assert x["score"]["thesis"]["hit"] and not x["score"]["expected"]["hit"]
    assert x["score"]["mechanism"] == "refuted"
    assert x["trace"][0]["weakest"] == "migration" and [i["next_check"] for i in x["trace"]] == [
        "price",
        "price",
        "net",
        "price",
    ]


def test_posthoc_attribution_recovers_archived_traces():
    r = audit.run()
    assert r == json.loads((study.HERE / "audit.json").read_text(encoding="utf-8"))
    assert r["n"] == 21 and r["decided"] == 5
    assert sum(bool(v["opposite"]) for v in r["cases"].values()) == 5


def test_conjunction_shared_ancestor_and_order_invariance():
    x = raw()
    # net and price both require cost. The common prerequisite must only contribute once.
    x["graph"]["nodes"].insert(
        0, {**x["graph"]["nodes"][0], "id": "renewal", "claim": "新約開始履行", "parents": ["net", "price"]}
    )
    x["assumptions"]["renewal"] = {"prior": 0.5, "effects": {"opex": 1}, "rationale": "新約文件費"}
    p = model.Plan(**x)
    got = model.evaluate(p)
    assert got["chain_probability"] == pytest.approx(0.9 * 0.8 * 0.65 * 0.8 * 0.7 * 0.5)
    assert state(got, "renewal")["probability"] == got["chain_probability"]
    assert state(got, "price")["conditional"] == 0.7
    assert state(got, "rival")["probability"] == 0.2
    x["graph"]["nodes"].reverse()
    rev = model.evaluate(model.Plan(**x))
    for key in ["chain_probability", "expected_eps", "risk_eps", "weakest", "next_check", "scenarios"]:
        assert got[key] == rev[key]


def test_bayes_traces_and_contradictions():
    p = study.gpu()
    empty = model.evaluate(p)
    finding = observed(p, "fit", 80)
    a = model.evaluate(p, [finding])
    assert state(a, "fit")["probability"] == pytest.approx(0.9 * 0.8 / (0.9 * 0.8 + 0.1 * 0.2))
    assert state(a, "net")["probability"] > state(empty, "net")["probability"]
    assert state(a, "net")["status"] == "unknown"
    assert state(a, "rival")["probability"] == 0.2
    assert state(empty, "fit")["after_check"]["support"] == a["expected_eps"]
    other = observed(p, "fit", 75).model_copy(update={"source": "不同來源"})
    b = model.evaluate(p, [finding, other])
    assert b["mechanism"] == "conflicting" and b["expected_eps"] == empty["expected_eps"]
    unknown = model.Finding(
        **study.SIM, source="未披露", quote="樣本不足", judgment="unknown", node_id="price", note="未知"
    )
    c = model.evaluate(p, [unknown])
    assert c["expected_eps"] == empty["expected_eps"] and c["next_check"] != "price"
    full = [observed(p, n.id, p.assumptions[n.id].threshold) for n in p.graph.nodes]
    assert model.evaluate(p, full[:-1])["mechanism"] == "supported"
    all_true = model.evaluate(p, full)
    assert all_true["mechanism"] == "competing" and not all_true["next_check"]


@pytest.mark.parametrize(
    "kind", ["mixed", "negative", "missing", "wrong_leaf", "excess", "prior", "invalid_key"]
)
def test_bad_financial_inputs(kind):
    x = raw()
    a = x["assumptions"]
    if kind == "mixed":
        a["net"]["effects"]["revenue"] = -300
    if kind == "negative":
        a["net"]["effects"]["recognized"] = -110
    if kind == "missing":
        del a["price"]
    if kind == "wrong_leaf":
        a["price"]["effects"] = {}
    if kind == "excess":
        x["baseline"]["product"]["unit_cogs"] = 61
    if kind == "prior":
        a["net"]["prior"] = 1
    if kind == "invalid_key":
        x["baseline"]["key"]["duration"] = "year"
    with pytest.raises((ValidationError, EarningsError)):
        model.evaluate(model.Plan(**x))


def test_cost_stop_and_aggregate():
    x = raw()
    del x["baseline"]["product"]
    for k, a in x["assumptions"].items():
        a.update(
            cost_eps="100",
            effects={"revenue": -100} if k == "net" else {"gross_margin": "-.01"} if k == "price" else {},
        )
    r = model.evaluate(model.Plan(**x))
    assert not r["next_check"] and r["stop"]
    assert r["attribution"]["parts"]["sales"] == "-0.032"
    assert r["attribution"]["parts"]["margin"] == "-0.0792"
    for a in x["assumptions"].values():
        a.update(cost_eps=0, reliability=0.5)
    assert not model.evaluate(model.Plan(**x))["next_check"]


def test_guard_time_citations_thresholds():
    p = study.gpu()
    a = observed(p, "cost", 10)
    with pytest.raises(ValidationError):
        model.Finding(**(a.model_dump() | {"obtained_at": "2020-01-01T00:00:00Z"}))
    for overrides in [
        {"node_id": "other"},
        {"unit": "年"},
        {"quote": "資料未公開"},
        {"value": None, "unit": None, "judgment": "support"},
    ]:
        with pytest.raises(EarningsError):
            model.evaluate(p, [a.model_copy(update=overrides)])
    for overrides in [{"quote": "10月"}, {"source": "另一網址"}]:
        with pytest.raises(EarningsError):
            model.evaluate(p, [a, a.model_copy(update=overrides)])
    assert model.classify(p, a) == "support" and model.classify(p, observed(p, "cost", 13)) == "contradict"


def test_allowlist_restricted_generation_and_fallback():
    e = dict(kind="disclosure", quote="原規格驗收合格比例 85%", **study.SIM)
    card = {**study.GPU, "evidence_ids": ["ok", "future", "synthetic"]}
    r = {
        "as_of": "2025-01-25T00:00:00Z",
        "evidence": [
            dict(e, id="ok"),
            dict(e, id="unrelated"),
            dict(e, id="future", obtained_at="2025-02-01T00:00:00Z"),
            dict(e, id="synthetic", synthetic=True),
        ],
    }
    candidate = raw()["graph"]

    def response(schema, prompt, data):
        assert schema == graph.Graph and data["quotes"] == [{"id": "ok", "quote": e["quote"]}]
        assert "不設定多平空配額" in prompt
        return candidate

    adapter = SimpleNamespace(_generate=response)
    n = candidate["nodes"][0]
    n.update(claim="原規格驗收至少 85%", evidence_ids=["ok"])
    assert graph.generate(r, card, adapter)["method"] == "model"
    for changes in [
        {"evidence_ids": ["unrelated"]},
        {"evidence_ids": ["future"]},
        {"evidence_ids": []},
        {"evidence_ids": ["ok"], "claim": "節省 99%"},
    ]:
        n.update(changes)
        result = graph.generate(r, card, adapter)
        assert result["method"] == "local" and result["fallback"] and result["calls"] == 1

    def offline(*_):
        raise AdapterError("private")

    assert "private" not in str(graph.generate(r, card, SimpleNamespace(_generate=offline)))
    assert graph.generate(r, card, Fixture())["calls"] == 0


def prepare(tmp_path):
    db = Store(tmp_path / "test.sqlite")
    event = Event(event_text="自研 ASIC 與 GPU 淨價", research_target="GPU", as_of="2024-09-30T12:00:00Z")
    rid = db.create(event, Fixture())["report_id"]
    draft = graph.drafts(db.revision(rid, 1))[0]
    payload = {**raw(), "card_id": draft["card_id"], "original_sha256": draft["original_sha256"]}
    return db, rid, payload


def test_config_integrity_and_no_stance_quota(tmp_path, monkeypatch):
    db, rid, _payload = prepare(tmp_path)
    original = db.revision(rid, 1)
    event = db.event(rid)
    assert "v25" not in original
    monkeypatch.setenv("RESEARCH_V25_MODE", "local")
    alt = db.create(event, Fixture())["report_id"]
    assert alt != rid and db.create(event, Fixture())["report_id"] == alt
    local = db.revision(alt, 1)
    assert local["hypotheses"] == original["hypotheses"]
    assert local["forecast_translation"] == original["forecast_translation"]
    assert all(d["calls"] == 0 for d in local["v25"]["items"])
    assert "V25 中間原因與反證" in local["markdown"]
    monkeypatch.setenv("RESEARCH_V25_MODE", "model")

    class Engine(Fixture):
        def _generate(self, schema, prompt, data):
            return raw()["graph"]

    generated = db.revision(db.create(event, Engine())["report_id"], 1)
    assert generated["v25"]["items"][0]["method"] == "model"
    assert sum(d["calls"] for d in graph.drafts(generated)) == 1
    assert generated["forecast_translation"] == original["forecast_translation"]
    assert generated["hypotheses"] == original["hypotheses"]
    assert [x["question"] for x in graph.drafts(generated)] == [x["question"] for x in graph.cards(original)]
    monkeypatch.setenv("RESEARCH_V25_MODE", "oops")
    with pytest.raises(EarningsError):
        db.create(event, Fixture())


def test_api_lock_actual_then_refutation_and_excel(tmp_path):
    db, rid, payload = prepare(tmp_path)
    before = db.revision(rid, 1)
    path = f"/reports/{rid}/revisions/1/forecast-translation/causal"
    payload["assumptions"]["fit"]["rationale"] = "=2+2"
    with TestClient(create_app(db, Fixture())) as api:
        assert api.get(path).json()["records"] == []
        assert api.post(path + "/generate", json={"card_id": "F1"}).json()["fallback"] == "model_unavailable"
        assert api.post(path + "/preview", json=dict(payload, original_sha256="a" * 64)).status_code == 422
        wrong = deepcopy(payload)
        wrong["graph"]["nodes"][0]["evidence_ids"] = ["foreign"]
        assert api.post(path + "/register", json=wrong).status_code == 422
        assert api.post(path + "/register", json=dict(payload, purpose="live")).status_code == 422
        preview = api.post(path + "/preview", json=payload)
        assert preview.status_code == 200
        response = api.post(path + "/register", json=payload)
        assert response.status_code == 200, response.text
        row = response.json()
        assert row["current"] == row["frozen"] == preview.json()
        assert api.post(path + "/register", json=payload).json() == row
        url = path + "/" + row["id"] + "/update"
        actual = dict(
            **study.SIM, eps="0.92", source="模擬", quote="EPS 0.92", key=payload["baseline"]["key"]
        )
        for bad in [
            dict(actual, quote="EPS 90"),
            dict(actual, key=dict(actual["key"], issuer="另一發行人")),
            dict(actual, published_at="2024-11-01T00:00:00Z"),
        ]:
            assert api.post(url, json={"version": 0, "actual": bad}).status_code == 422
        settled = api.post(url, json={"version": 0, "actual": actual}).json()
        assert settled["score"]["thesis"]["hit"] and settled["score"]["mechanism"] == "unverified"
        assert settled["current"] == row["current"]
        assert api.post(url, json={"version": 1, "actual": actual}).status_code == 422
        observation = observed(study.gpu(), "migration", 2).model_dump(mode="json")
        assert api.post(url, json={"version": 0, "finding": observation}).status_code == 409
        got = api.post(url, json={"version": 1, "finding": observation}).json()
        assert got["score"]["thesis"]["hit"] and got["score"]["mechanism"] == "refuted"
        assert got["score_at_resolution"] == settled["score"]
        assert got["current"]["expected_eps"] != got["frozen"]["expected_eps"]
        assert got["version"] == 2 and len(got["events"]) == 2 and got["frozen"] == row["frozen"]
        assert api.post(url, json={"version": 2, "finding": observation}).status_code == 422
        assert api.get(path).json()["records"] == [got]
        response = api.get(path.removesuffix("/causal") + ".xlsx")
        book = load_workbook(BytesIO(response.content))
        assert book["查證紀錄"].max_row == 3
        assert book["因果假說"]["Q2"].value == "unverified" and book["因果假說"]["R2"].value == "refuted"
        assert book["中間查核"]["S2"].data_type == "s"
        assert book["中間查核"]["S2"].value == "=2+2"
    assert db.revision(rid, 1) == before


def test_live_no_backfill_or_replay_relabel(tmp_path):
    db, rid, payload = prepare(tmp_path)
    payload["baseline"]["key"]["period_end"] = (date.today() + timedelta(days=120)).isoformat()
    plan = model.Plan(**dict(payload, purpose="live"))
    r = session.register(db, rid, 1, plan)
    with pytest.raises(EarningsError, match="登記後"):
        session.update(db, rid, 1, r["id"], session.Update(version=0, finding=observed(plan, "net", 800)))
    assert session.record(db, rid, 1, r["id"])["version"] == 0


def test_public_lookup_never_sends_private_text(tmp_path, monkeypatch):
    db, rid, payload = prepare(tmp_path)
    payload["graph"]["nodes"][0].update(check="私人估算")
    p = model.Plan(**payload)
    r = session.register(db, rid, 1, p)

    class Search(Fixture):
        def search(self, schema, instruction, context):
            s = json.dumps(context, ensure_ascii=False)
            assert "私人估算" not in s and "模擬案例" not in s and "operating_question" in s
            return schema(
                sources=[
                    {"url": "https://sec.gov/public", "published_on": "2025-01-01", "summary": "規格待查"}
                ],
                gaps=[],
            ), [{"results": [{"url": "https://sec.gov/public"}]}]

    def lookup(node=None, budget=1):
        return session.lookup(db, rid, 1, r["id"], session.Lookup(node_id=node, budget=budget), Search())

    assert lookup()["status"] == "disabled"
    event = db.event(rid).model_copy(update={"search_mode": "live", "search_domains": ["sec.gov"]})
    monkeypatch.setattr(db, "event", lambda _: event)
    assert lookup(budget=0)["calls"] == 0
    assert lookup()["node_id"] == r["current"]["next_check"]
    assert lookup("fit")["calls"] == 1
    assert lookup("fit")["status"] == "hit"
    assert session.record(db, rid, 1, r["id"]) == r


def test_existing_forecast_anchor_and_accounting(tmp_path):
    db = Store(tmp_path / "active.db")
    book = old.PRIOR["ADBE"]
    end = old.read(old.OLD / "2026-Q2" / "outcomes.json")["ADBE"]["end"]
    request = old.v.Request(snapshot=book, strategy="v24", period_end=end)
    event = Event(
        event_text="ADBE 產品報價與替代方案",
        research_target="ADBE",
        as_of=request.snapshot.quarters[-1].published,
    )
    rid = db.create(event, Fixture())["report_id"]
    anchor = old.v.freeze(db, rid, 1, request)
    view = session.view(db, rid, 1)
    assert view["accounting"][0]["forecast"]["delta"] == anchor["rows"]["eps"]["delta"]
    base = view["anchors"][0]
    assert base["active_id"] == anchor["id"]
    d = view["drafts"][0]
    payload = dict(raw(), card_id=d["card_id"], original_sha256=d["original_sha256"], active_id=anchor["id"])
    payload["baseline"].update(base["baseline"])
    payload["baseline"]["product"] = raw()["baseline"]["product"]
    session.register(db, rid, 1, model.Plan(**payload))
    payload["baseline"]["revenue"] = "15000000"
    with pytest.raises(EarningsError, match="基準"):
        session.checked(db, rid, 1, model.Plan(**payload))


def test_mcp_read_preview_and_actions(tmp_path):
    db, rid, payload = prepare(tmp_path)
    server = create_server(db, Fixture())

    async def call(action, **kwargs):
        _, response = await server.call_tool(
            "forecast_causal" + action, dict(report_id=rid, revision=1, **kwargs)
        )
        return response

    async def run():
        assert (await call(""))["version"] == 25
        result = await call("", inputs=payload)
        saved = await call("_register", inputs=payload, request_id="v25-test-register")
        assert saved["frozen"] == result
        check = await call("_lookup", key=saved["id"], inputs={"budget": 0}, request_id="v25-test-lookup")
        assert check["calls"] == 0
        updated = await call(
            "_update",
            key=saved["id"],
            inputs={"version": 0, "finding": observed(study.gpu(), "price", 2).model_dump(mode="json")},
            request_id="v25-test-update",
        )
        assert updated["current"]["mechanism"] == "refuted"
        assert (await call("_generate", inputs={"card_id": "F1"}, request_id="v25-test-generate"))[
            "method"
        ] == "local"

    asyncio.run(run())


def test_child_does_not_reuse_model_claims_and_ledgers(tmp_path, monkeypatch):
    class Engine(Fixture):
        def _generate(self, schema, prompt, data):
            return raw()["graph"]

    monkeypatch.setenv("RESEARCH_V25_MODE", "model")
    db = Store(tmp_path / "child.db")
    event = Event(event_text="自研 ASIC 與 GPU 淨價", research_target="GPU", as_of="2024-09-30T12:00:00Z")
    rid = db.create(event, Engine())["report_id"]
    original = db.revision(rid, 1)
    draft = graph.drafts(original)[0]
    assert draft["method"] == "model"
    p = model.Plan(**dict(raw(), card_id=draft["card_id"], original_sha256=draft["original_sha256"]))
    session.register(db, rid, 1, p)
    revision = db.save_child(rid, 1, original)
    assert session.records(db, rid, revision) == {}
    assert all(d["method"] == "local" and d["calls"] == 0 for d in graph.drafts(db.revision(rid, revision)))
    assert db.revision(rid, 1) == original


def test_outcome_cannot_be_reused_as_node_evidence(tmp_path):
    db, rid, payload = prepare(tmp_path)
    plan = model.Plan(**payload)
    r = session.register(db, rid, 1, plan)
    actual = model.Actual(
        **study.SIM, eps="0.92", source="模擬", quote="EPS 0.92", key=payload["baseline"]["key"]
    )
    session.update(db, rid, 1, r["id"], session.Update(version=0, actual=actual))
    item = model.Finding(
        **study.SIM, source="模擬", quote="eps  0.92", node_id="price", value=".92", unit="%", note="重複"
    )
    with pytest.raises(EarningsError, match="不同的原文"):
        session.update(db, rid, 1, r["id"], session.Update(version=1, finding=item))
