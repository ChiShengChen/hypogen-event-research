"""V26 point-in-time history, causal separation, settlement and replay invariants."""

import asyncio
from copy import deepcopy
from decimal import Decimal as D
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pydantic import ValidationError

from research.industry.forecast.v26 import diagnostic, example, study
from research_app import causal_graph, causal_session
from research_app import historical_estimates as history
from research_app import historical_sec as sec
from research_app import historical_session as session
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.sec_quarters import Quarter, Snapshot
from research_app.store import Store


def files(ticker="ADSK"):
    panel = study.source("transfer")
    raw = study.old.read(panel / "inputs.json")["cases"][ticker]
    target = study.old.read(panel / "outcomes.json")[ticker]
    later = dict(raw, quarters=[*raw["quarters"], target])
    return raw, later


def build(tmp_path, kind="direct"):
    db = Store(tmp_path / "v26.db")
    raw, _ = files()
    date = Snapshot(**raw).quarters[-1].published
    event = Event(
        event_text="自研 ASIC 與 GPU 淨價",
        research_target="GPU" if kind == "direct" else "ADSK",
        as_of="2024-09-30T12:00:00Z" if kind == "direct" else date,
    )
    rid = db.create(event, Fixture())["report_id"]
    if kind == "direct":
        draft = causal_graph.drafts(db.revision(rid, 1))[0]
        req = example.example().model_dump(mode="json")
        req.update(card_id=draft["card_id"], original_sha256=draft["original_sha256"], graph=draft["graph"])
    else:
        req = {"kind": "sec", "snapshot": raw}
    return db, rid, req, f"/reports/{rid}/revisions/1/forecast-translation/causal/history"


def post(client, path, data):
    result = client.post(path, json=data)
    assert result.status_code == 200, result.text[:1000]
    return result.json()


def test_replay_and_gpu_example():
    fresh = study.lock()
    assert fresh == study.old.read(study.LOCK)
    result = study.score(fresh)
    assert result == study.old.read(study.RESULTS)
    assert result["overall"]["complete"] == 94
    assert result["overall"]["nodes"]["gross_margin"]["n"] == result["overall"]["nodes"]["revenue"]["k"]
    assert example.run() == study.old.read(study.HERE / "gpu.json")


def test_wrong_lock_never_reads_outcomes(monkeypatch):
    frozen = study.old.read(study.LOCK)
    frozen["cases"]["transfer/ADSK"]["models"]["v26_median"] = "0"
    read = study.old.read

    def guard(path):
        assert path.name != "outcomes.json"
        return read(path)

    monkeypatch.setattr(study.old, "read", guard)
    with pytest.raises(ValueError, match="changed forecasts"):
        study.score(frozen)


def test_conditions_require_all_ancestors_once():
    parents = dict(root=[], a=["root"], b=["root"], end=["a", "b"])
    complete = dict.fromkeys(parents, True)
    rows = [
        (str(i), {**complete, **edits}, {})
        for i, edits in enumerate(
            [
                {},
                {"root": False},
                {"root": None},
                {"a": False},
                {"b": None},
                {"end": None},
                {"end": False},
                {},
            ]
        )
    ]
    nodes, gaps = history.summarize(parents, {}, rows)
    end = nodes["end"]
    assert not gaps and end["n"] == 3 and end["k"] == 2 and end["prior"] == 0.6
    assert end["blocked"] == ["1", "2", "3", "4"] and end["missing"] == ["5"]
    assert end["eligible"] == ["0", "6", "7"] and end["positives"] == ["0", "7"]


def test_history_estimation_and_intervals():
    result = example.run()["result"]
    net = result["nodes"]["net"]
    assert net["n"] == 7 and net["k"] == 6 and net["prior"] == pytest.approx(7 / 9)
    assert net["wilson95"] == pytest.approx([0.48687217, 0.97432038])
    assert net["effects"]["recognized"] == {"n": 6, "p10": "-14", "p50": "-10", "p90": "-6"}
    assert result["forecast"]["mechanism"] == "unverified"
    assert all(n["status"] == "unknown" for n in result["forecast"]["nodes"])
    assert history.proportion(0, 3)[1][0] == 0 and history.proportion(3, 3)[1][1] == 1


def test_observed_zero_survives_missing_amount():
    rows = [(str(i), {"a": True}, {"a": d}) for i, d in enumerate([{"opex": D(0)}, {}, {"opex": D(2)}])]
    nodes, gaps = history.summarize({"a": []}, {"a": ["opex"]}, rows)
    assert not gaps
    assert nodes["a"]["effects"]["opex"] == {"n": 2, "p10": "0.2", "p50": "1", "p90": "1.8"}


@pytest.mark.parametrize(
    "problem",
    [
        "duplicate_id",
        "copy_quote",
        "number",
        "unknown",
        "not_true",
        "bad_effect",
        "wrong_basis",
        "duplicate_driver",
        "unknown_check",
        "leaf",
        "invalid_dates",
    ],
)
def test_direct_rejects_bad_history(problem):
    raw = example.example().model_dump(mode="json")
    first, second = raw["cases"][:2]
    if problem == "duplicate_id":
        first["case_id"] = " SIM-2 "
    if problem == "copy_quote":
        first["quote"] = " " + second["quote"].replace(" ", "") + " "
    if problem == "number":
        first["states"]["fit"] = 1
    if problem == "unknown":
        first["states"]["revenue"] = True
    if problem == "not_true":
        first["states"]["net"] = False
    if problem == "bad_effect":
        first["effects"]["net"]["net_price"] = -10
    if problem == "wrong_basis":
        raw["drivers"]["net"] = ["revenue"]
    if problem == "duplicate_driver":
        raw["drivers"]["net"] = ["recognized", "recognized"]
    if problem == "unknown_check":
        raw["checks"]["unknown"] = {}
    if problem == "leaf":
        raw["drivers"].pop("net")
    if problem == "invalid_dates":
        first["obtained_at"] = "2022-01-01T00:00:00Z"
    with pytest.raises(ValidationError):
        history.Direct.model_validate(raw)


@pytest.mark.parametrize("problem", ["future", "card", "citation", "period", "anchor", "live"])
def test_direct_binds_cutoff_and_original(tmp_path, problem):
    db, rid, req, _ = build(tmp_path)
    if problem == "future":
        req["cases"][0]["obtained_at"] = "2024-09-30T12:00:01Z"
    if problem == "card":
        req["original_sha256"] = "a" * 64
    if problem == "citation":
        req["graph"]["nodes"][0]["evidence_ids"] = ["foreign"]
    if problem == "period":
        req["baseline"]["key"]["period_end"] = "2024-09-29"
    if problem == "anchor":
        req["active_id"] = "f" * 64
    if problem == "live":
        req["purpose"] = "live"
    with pytest.raises(EarningsError):
        session.preview(db, rid, 1, history.Direct(**req))


@pytest.mark.parametrize("case", ["missing_priors", "one_effect", "impossible", "zero_leaf"])
def test_sparse_or_impossible_never_fills_zero(tmp_path, case):
    db, rid, raw, _ = build(tmp_path)
    if case == "missing_priors":
        raw["cases"] = raw["cases"][:2]
    elif case == "one_effect":
        for row in raw["cases"][1:]:
            row["effects"].pop("net", None)
    else:
        for row in raw["cases"][:6]:
            row["effects"]["net"]["recognized"] = -110 if case == "impossible" else 0
    req = history.Direct(**raw)
    result = session.preview(db, rid, 1, req)
    assert result["gaps"] and not result["forecast"] and not result["plan"]
    if case == "missing_priors":
        assert result["nodes"]["net"]["prior"] is None
    if case == "one_effect":
        assert result["nodes"]["net"]["effects"]["recognized"] == {"n": 1}
    with pytest.raises(EarningsError, match="資料不足"):
        session.register(db, rid, 1, session.Freeze(inputs=req, fingerprint=result["fingerprint"]))
    assert not causal_session.records(db, rid, 1)


def test_sec_pairing_probabilities_and_accounting():
    raw, later = files()
    req = sec.FilingInput(kind="sec", snapshot=raw)
    cutoff = req.snapshot.quarters[-1].published
    s = sec.estimate(req, cutoff)
    assert s == sec.estimate(sec.FilingInput(kind="sec", snapshot=later), cutoff)
    assert s["n_cases"] == 14
    assert s["nodes"]["revenue"]["k"] == 14 and s["nodes"]["gross_margin"]["k"] == 10
    assert s["nodes"]["revenue"]["prior"] == 0.9375
    assert s["nodes"]["gross_margin"]["prior"] == 0.6875
    assert all(s["sources"][p["outcome"]]["filed"] < cutoff.date().isoformat() for p in s["training"])
    worlds = s["forecast"]["scenarios"]
    assert len(worlds) == 6 and sum(float(w["probability"]) for w in worlds) == pytest.approx(1)
    assert all("revenue" in w["enabled"] for w in worlds if "gross_margin" in w["enabled"])
    assert sum(float(w["probability"]) * float(w["rows"]["eps"]) for w in worlds) == pytest.approx(
        float(s["forecast"]["expected_eps"])
    )
    actual = sec.score(s, Quarter(**later["quarters"][-1]))
    assert actual["eps"] == "2.68"
    assert actual["nodes"]["revenue"]["brier"] == "0.00390625"


def test_margin_skipped_when_sales_not_continuing():
    raw, later = files()
    req = sec.FilingInput(kind="sec", snapshot=raw)
    result = sec.estimate(req, req.snapshot.quarters[-1].published)
    actual = Quarter(
        **dict(
            later["quarters"][-1],
            revenue=result["anchor"]["revenue"],
            gross="1000000000",
            operating_income="500000000",
        )
    )
    scored = sec.score(result, actual)["nodes"]
    assert not scored["revenue"]["continued"]
    assert not scored["gross_margin"]["eligible"] and scored["gross_margin"]["brier"] is None
    assert scored["opex"]["brier"] is not None


@pytest.mark.parametrize("ticker", ["HON", "NFLX", "NOW"])
def test_share_review_keeps_node_probabilities_only(ticker):
    raw, _ = files(ticker)
    req = sec.FilingInput(kind="sec", snapshot=raw)
    s = sec.estimate(req, req.snapshot.quarters[-1].published)
    assert s["share_basis"]["review"] and not s["forecast"]
    assert s["gaps"] and all(node["prior"] is not None for node in s["nodes"].values())


def test_same_company_and_historical_vintage(tmp_path):
    db, rid, req, _ = build(tmp_path, "sec")
    for edit in [dict(snapshot=files("KMB")[0]), dict(purpose="live"), dict(period_end="2029-04-01")]:
        with pytest.raises(EarningsError):
            session.preview(db, rid, 1, sec.FilingInput(**(req | edit)))


def test_zero_event_signal_and_no_pairs(tmp_path):
    db, rid, req, _ = build(tmp_path, "sec")
    req["snapshot"]["quarters"] = req["snapshot"]["quarters"][-4:]
    quarters = req["snapshot"]["quarters"]
    quarters[-1]["revenue"] = "3000000000"
    quarters[-4]["revenue"] = "3000000000"
    result = session.preview(db, rid, 1, sec.FilingInput(**req))
    assert not result["forecast"] and result["n_cases"] == 0
    assert any("無年變化" in gap for gap in result["gaps"])


@pytest.mark.parametrize("kind", ["direct", "sec"])
def test_api_fingerprint_archive_replay_excel_and_revision(tmp_path, kind):
    db, rid, req, path = build(tmp_path, kind)
    original = db.revision(rid, 1)
    if kind == "direct":
        req["cases"][0]["source"] = "=2+2"
    else:
        req["snapshot"] = files()[1]  # includes the later actual, which must not be stored
    with TestClient(create_app(db, Fixture())) as client:
        result = post(client, path + "/preview", req)
        fp = result["fingerprint"]
        assert not causal_session.records(db, rid, 1) and not session.records(db, rid, 1)
        changed = deepcopy(req)
        if kind == "direct":
            changed["cases"][0]["source"] = "另一來源"
        else:
            changed["snapshot"]["quarters"][0]["revenue"] = "5000000000"
        assert client.post(path + "/register", json=dict(inputs=changed, fingerprint=fp)).status_code == 422
        frozen = dict(inputs=req, fingerprint=fp)
        record = post(client, path + "/register", frozen)
        assert record == post(client, path + "/register", frozen)
        assert record["id"] == fp
        history_data = record["history"] if kind == "direct" else record
        assert post(client, path + "/preview", history_data["inputs"]) == result
        if kind == "direct":
            assert record["frozen"] == result["forecast"] and record["version"] == 0
            assert not client.get(path).json()["records"]
            finding = dict(
                node_id="migration",
                value=2,
                unit="%",
                note="低於門檻",
                source="另一次查核",
                quote="只有 2% 遷移",
                published_at="2025-01-10T00:00:00Z",
                obtained_at="2025-01-11T00:00:00Z",
            )
            response = post(
                client, path.removesuffix("/history") + "/" + fp + "/update", dict(version=0, finding=finding)
            )
            assert response["current"]["mechanism"] == "refuted"
            assert response["frozen"]["mechanism"] == "unverified"
            assert response["history"] == record["history"]
        else:
            assert len(record["inputs"]["snapshot"]["quarters"]) == len(files()[0]["quarters"])
            assert not causal_session.records(db, rid, 1)
            assert client.get(path).json()["records"] == [record]
            resolve = path + "/" + fp + "/resolve"
            for invalid in [files()[0], files("KMB")[1], dict(req["snapshot"], cik="0000000001")]:
                assert client.post(resolve, json=invalid).status_code == 422
            actual = post(client, resolve, req["snapshot"])
            assert actual["eps"] == "2.68" and post(client, resolve, req["snapshot"]) == actual
            changed["snapshot"]["quarters"][-1]["eps"] = "2.69"
            assert client.post(resolve, json=changed["snapshot"]).status_code == 422
            current = client.get(path).json()["records"][0]
            assert current["estimate"] == result and current["actual"] == actual
        check = client.get(path + "/" + fp + "/verify")
        assert check.json() == {"matches": True, "registered": fp, "recomputed": fp}
        book = load_workbook(BytesIO(client.get(path.split("/causal")[0] + ".xlsx").content))
        assert book["歷史估計"]["A2"].value == fp
        assert book["歷史樣本"].max_row == result["n_cases"] + 1
        if kind == "direct":
            assert book["歷史樣本"]["C2"].value == "=2+2" and book["歷史樣本"]["C2"].data_type == "s"
        else:
            assert book["歷史估計"]["X2"].value == 2.68
            assert book["配對敏感度"].max_row == 15
            assert book["配對敏感度"]["G2"].value is not None
        assert db.revision(rid, 1) == original
        child = db.save_child(rid, 1, original)
        assert not session.records(db, rid, child) and not causal_session.records(db, rid, child)
        assert session.preview(db, rid, child, session.Freeze(**frozen).inputs)["fingerprint"] != fp


def test_mcp_history(tmp_path):
    db, rid, req, _ = build(tmp_path, "sec")
    server = create_server(db, Fixture())

    async def call(name="", **kw):
        _, result = await server.call_tool("forecast_history" + name, dict(report_id=rid, revision=1, **kw))
        return result

    async def run():
        result = await call(inputs=req)
        assert (await call())["records"] == []
        freeze = dict(inputs=req, fingerprint=result["fingerprint"])
        saved = await call("_register", inputs=freeze, request_id="v26-sec-register")
        assert saved["estimate"] == result
        actual = await call("_resolve", key=saved["id"], snapshot=files()[1], request_id="v26-sec-check")
        assert actual["eps"] == "2.68"
        assert (await call("_verify", key=saved["id"]))["matches"]
        assert (await call())["records"][0]["actual"] == actual

    asyncio.run(run())


@pytest.mark.parametrize("stale", [True, False])
def test_training_rows_do_not_become_current_evidence(tmp_path, stale):
    db, rid, raw, path = build(tmp_path)
    with TestClient(create_app(db, Fixture())) as client:
        preview = post(client, path + "/preview", raw)
        key = preview["fingerprint"]
        post(client, path + "/register", {"inputs": raw, "fingerprint": key})
        finding = {
            "node_id": "fit",
            "value": 100,
            "unit": "%",
            "note": "查核",
            "source": "文字",
            "quote": "比例 100%" if stale else raw["cases"][0]["quote"],
            "published_at": preview["as_of"] if stale else "2025-01-01T00:00:00Z",
            "obtained_at": "2025-01-02T00:00:00Z",
        }
        response = client.post(
            path.removesuffix("/history") + "/" + key + "/update", json={"version": 0, "finding": finding}
        )
        assert response.status_code == 422
        assert ("截點" if stale else "歷史引文") in response.json()["detail"]
        assert causal_session.record(db, rid, 1, key)["version"] == 0


def test_verify_detects_modified_saved_output(tmp_path):
    import json

    db, rid, req, _ = build(tmp_path, "sec")
    result = session.preview(db, rid, 1, sec.FilingInput(**req))
    key = result["fingerprint"]
    saved = session.register(db, rid, 1, session.Freeze(inputs=req, fingerprint=key))
    saved["estimate"]["forecast"]["expected_eps"] = "0"
    with db.connection() as connection:
        connection.execute(
            "UPDATE earnings_log SET payload=? WHERE action_key=?",
            (json.dumps({k: saved[k] for k in ("estimate", "inputs")}), key),
        )
    assert not session.verify(db, rid, 1, key)["matches"]


def test_post_hoc_sensitivity_never_changes_lock():
    result = diagnostic.run()
    assert result == study.old.read(study.HERE / "diagnostic.json")
    assert result["n"] == 94 and result["attempts"] == 1193 and not result["skipped"]
    assert result["worst_stability"] == "transfer/MMM"
    assert sum(D(x) for x in result["average_attribution"].values()) == D(result["mean_delta"])
    for item in result["cases"].values():
        assert abs(sum(D(x) for x in item["attribution"].values()) - D(item["delta"])) <= D(".00000002")


def test_sensitivity_is_a_complete_reestimate():
    raw, _ = files()
    req = sec.FilingInput(kind="sec", snapshot=raw)
    result = sec.estimate(req, req.snapshot.quarters[-1].published, stress=True)
    trials = result["sensitivity"]["trials"]
    assert len(trials) == result["n_cases"] == 14
    assert all(t["median_eps"] is not None for t in trials)
    rows = [(str(i), dict.fromkeys(sec.PARENTS, True), {k: {k: D(1)} for k in sec.PARENTS}) for i in range(3)]
    diagnostic_data = sec.sensitivity(rows, {}, {"median_eps": "1.2"})
    assert diagnostic_data["n"] == 0 and diagnostic_data["unavailable"] == 3
    assert all(t["median_eps"] is None and t["gaps"] for t in diagnostic_data["trials"])
    assert diagnostic_data["max_move"] is None
