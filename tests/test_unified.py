"""Offline event generation, joint decisions and revision-local settlement."""

import asyncio
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from research_app import contrast, unified_pool, unified_session
from research_app.adapters import AdapterError, Fixture
from research_app.api import create_app
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

EVENT = "青橋客運增加班次，並以電動巴士替換柴油車。"
CONTEXT = {"event": EVENT, "issuer": "青橋客運", "period": "2025Q1"}
FIRST = {
    "clue": "客運增加班次",
    "metric": "每班載客數年差",
    "unit": "人",
    "baseline": "同路線去年同季每班載客數",
    "upper_mechanism": "便利性吸引新客",
    "upper_reason": "縮短候車時間帶來的新客多於新增運能",
    "lower_mechanism": "乘客分流",
    "lower_reason": "客源固定而班次增加，拉低平均載客數",
    "source": "票證與行車紀錄",
    "assumption": "路線與站點不變",
    "confounder": "沿線人口改變",
    "switch_if": "若班次不變而調漲票價，改查票收",
    "alternative_metric": "每班票收年差",
}
SECOND = {
    **FIRST,
    "clue": "電動巴士替換柴油車",
    "metric": "每公里能源費年差",
    "unit": "元",
    "baseline": "同路線去年同季每公里能源費",
    "upper_mechanism": "尖峰充電",
    "upper_reason": "高峰電價抵消節能效益，成本上升",
    "lower_mechanism": "電動車能效較佳",
    "lower_reason": "能耗降低節省費用",
    "source": "車隊電費與油費明細",
    "assumption": "行車速度不變",
    "confounder": "油價變動",
}
ABSTAIN = {"proposal": None, "gap": "線索不足"}
PICK = {"pick": "K2", "reason": "比較基準較明確"}
EDGE = {"parent": "C1", "child": "C2", "odds_ratio": 3}
DEADLINE = "2025-05-01T00:00:00Z"


def proposal(fields):
    return {"proposal": fields, "gap": ""}


class Model(Fixture):
    def __init__(self, *answers):
        self.answers = iter(
            answers or [proposal(FIRST), proposal(SECOND), ABSTAIN, PICK]
        )
        self.calls = []

    def _generate(self, schema, prompt, data):
        self.calls.append((prompt, data))
        answer = next(self.answers)
        if isinstance(answer, Exception):
            raise answer
        return schema.model_validate(answer)


@pytest.fixture
def report(tmp_path):
    db = Store(tmp_path / "db")
    event = Event(
        event_text=EVENT,
        research_target=CONTEXT["issuer"],
        research_horizon=CONTEXT["period"],
        as_of="2025-01-01T00:00:00Z",
    )
    rid = db.create(event, Fixture())["report_id"]
    return db, rid, f"/reports/{rid}/revisions/1/forecast-translation/unified"


def configuration(pool):
    setting = {
        "side": "upper",
        "prior": 0.5,
        "reliability": 0.9,
        "availability": 0.9,
        "cost": 0.04,
    }
    return {
        "pool_key": pool["key"],
        "scope": CONTEXT["issuer"],
        "period": CONTEXT["period"],
        "period_end": "2025-03-31",
        "purpose": "historical_replay",
        "deadline": DEADLINE,
        "confirmed": True,
        "settings": [dict(setting, id="C1"), dict(setting, id="C2", reliability=0.8)],
        "budget": 0.08,
        "depth": 2,
        "size": 2,
    }


def check(version=0, **updates):
    fields = [FIRST, SECOND][version]
    observation = {
        "scope": CONTEXT["issuer"],
        "period": CONTEXT["period"],
        "metric": fields["metric"],
        "unit": fields["unit"],
        "source": f"Log {version}",
        "status": "observed",
        "quote": "年差 +12",
        "value": 12,
        "published_at": "2025-04-10T08:00:00Z",
        "obtained_at": "2025-04-11T08:00:00Z",
    }
    return {
        "version": version,
        "id": f"C{version + 1}",
        "observation": observation | updates,
    }


def post(api, path, body):
    result = api.post(path, json=body)
    assert result.is_success, result.text
    return result.json()


@pytest.fixture
def generated(report):
    db, _, path = report
    model = Model()
    with TestClient(create_app(db, model)) as api:
        pool = post(api, path + "/generate", {})
        assert api.get(path).json()["pools"] == [pool]
        yield api, path, configuration(pool)
    assert len(model.calls) == 4


def test_private_context_repair_and_blind_selection(report):
    db, rid, _ = report
    secret = "私人資料"
    snapshot = db.revision(rid, 1) | {
        "event_text": f"【上傳 PDF，文字擷取結果待核對。{secret}.pdf】\n{EVENT}",
        "hypotheses": [secret],
        "world_memory": {"leads": [secret]},
        "evidence": [{"quote": secret}],
        "earnings": {"notes": secret},
    }
    duplicate = dict(FIRST, metric="每班 載客數年差！")
    model = Model(
        proposal(FIRST),
        proposal(duplicate),
        AdapterError(secret),
        proposal(SECOND),
        PICK,
    )
    pool = unified_pool.generate(snapshot, model, unified_pool.Generate(max_calls=5))
    assert pool["ready"] and pool["calls"] == len(model.calls) == 5
    assert [row["status"] for row in pool["attempts"]] == [
        "accepted",
        "duplicate",
        "invalid",
        "accepted",
    ]
    assert secret not in str(model.calls) + str(pool)
    assert [data for _, data in model.calls[:3]] == [CONTEXT] * 3
    assert model.calls[3][1] == dict(CONTEXT, avoid=[FIRST["metric"]])
    ballot = model.calls[4][1]
    assert ballot == dict(CONTEXT, options=ballot["options"])
    assert set(ballot["options"]) == {"K1", "K2"}
    for option in ballot["options"].values():
        assert set(option) == {"clue", *contrast.Pair.model_fields}
    chosen = next(c for c in pool["candidates"] if c["id"] == pool["suggestion"]["id"])
    assert chosen["plan"]["metric"] == ballot["options"]["K2"]["metric"]
    assert chosen["plan"]["confirmed"] is False
    assert unified_pool.ballot(snapshot, pool["candidates"][::-1])[0] == ballot


def test_generation_cap_and_bad_ballot(report):
    db, rid, path = report
    model = Model()
    with TestClient(create_app(db, model)) as api:
        for body in [
            {"max_calls": 2},
            {"max_calls": 6},
            {"max_calls": "4"},
            {"event": EVENT},
        ]:
            assert api.post(path + "/generate", json=body).status_code == 422
        assert not model.calls
        pool = post(api, path + "/generate", {"max_calls": 3})
        assert pool["ready"] and pool["calls"] == len(model.calls) == 3
        assert pool["suggestion"]["id"] is None
    invalid = Model(proposal(FIRST), proposal(SECOND), ABSTAIN, dict(PICK, pick="K4"))
    pool = unified_pool.generate(
        db.revision(rid, 1), invalid, unified_pool.Generate(max_calls=5)
    )
    assert pool["calls"] == len(invalid.calls) == 4
    assert pool["ready"] and pool["suggestion"]["id"] is None


def test_insufficient_generation_never_starts(report):
    db, _, path = report
    model = Model(proposal(FIRST), proposal(dict(SECOND, clue="不存在的線索")), ABSTAIN)
    with TestClient(create_app(db, model)) as api:
        pool = post(api, path + "/generate", {})
        assert not pool["ready"] and pool["calls"] == len(model.calls) == 3
        assert [c["id"] for c in pool["candidates"]] == ["C1"]
        assert api.post(path + "/start", json=configuration(pool)).status_code == 422
    for snapshot, adapter in [
        ({"event_text": " "}, model),
        ({"event_text": EVENT}, Fixture()),
    ]:
        result = unified_pool.generate(snapshot, adapter, unified_pool.Generate())
        assert not result["ready"] and result["calls"] == 0


def test_bad_bindings_assumptions_and_graphs_never_register(generated):
    api, path, config = generated
    first, second = config["settings"]
    for change in [
        {"pool_key": "0" * 64},
        {"confirmed": False},
        {"scope": "別家公司"},
        {"period": "2025Q2"},
        {"purpose": "live"},
        {"settings": [first]},
        {"settings": [first, first]},
        {"settings": [first, dict(second, id="C3")]},
        {"settings": [first, dict(second, availability=1)]},
        {"settings": [first, dict(second, prior=True)]},
        {"settings": [first, dict(second, cost=-1)]},
        {"settings": [first, dict(second, reliability=0.4)]},
        {"settings": [first, dict(second, metric="竄改")]},
        {"edges": [EDGE, EDGE]},
        {"edges": [EDGE, dict(EDGE, parent="C2", child="C1")]},
        {"edges": [dict(EDGE, child="C1")]},
        {"edges": [dict(EDGE, parent="C3")]},
    ]:
        for route in ("/preview", "/start"):
            assert api.post(path + route, json=config | change).status_code == 422, (
                change
            )
    assert api.get(path).json()["sessions"] == []


@pytest.mark.parametrize(
    ("side", "outcome", "posterior"),
    [
        ("upper", "support", {"C1": 0.9, "C2": 0.725}),
        ("lower", "contradict", {"C1": 0.1, "C2": 0.525}),
    ],
)
def test_preview_and_directional_update_propagate_to_child(
    generated, side, outcome, posterior
):
    api, path, config = generated
    config["settings"][0]["side"] = side
    config["edges"] = [EDGE]
    preview = post(api, path + "/preview", config)
    assert preview["recorded_at"] is None
    assert api.get(path).json()["sessions"] == []
    config["settings"].reverse()
    start = post(api, path + "/start", config)
    assert start["recorded_at"] and start["key"] == preview["key"]
    assert start["state"] == preview["state"]
    state = start["state"]
    assert state["worlds"] == 4 and state["next_id"] == "C1"
    # Odds ratio 3 gives P(C2 | C1) = .75, P(C2 | ~C1) = .5.
    assert state["prior"] == pytest.approx({"C1": 0.5, "C2": 0.625})
    saved = post(api, f"{path}/{start['key']}/observe", check())
    assert saved["checks"][0]["decision"] == "upper"
    assert saved["checks"][0]["outcome"] == outcome
    assert saved["state"]["posterior"] == pytest.approx(posterior)
    assert post(api, path + "/start", config) == saved
    assert api.get(path).json()["sessions"] == [saved]


def test_stale_versions_retries_and_second_source(generated):
    api, path, config = generated
    start = post(api, path + "/start", config)
    url = f"{path}/{start['key']}/observe"
    for wrong in [check(1), dict(check(), id="C2")]:
        assert api.post(url, json=wrong).status_code == 409
    saved = post(api, url, check())
    assert saved["version"] == 1 and saved["state"]["next_id"] == "C2"
    retry = check(value="12.00", obtained_at="2025-04-11T16:00:00+08:00")
    assert post(api, url, retry) == saved
    for wrong in [check(source="changed"), dict(check(), version=1)]:
        assert api.post(url, json=wrong).status_code == 409
    for wrong in [
        check(1, obtained_at="2025-04-11T07:59:59Z"),
        check(1, source="LOG   0"),
        check(1, source="Log" + " " * 501 + "0"),
    ]:
        assert api.post(url, json=wrong).status_code == 422
    assert api.get(path).json()["sessions"] == [saved]
    final = post(api, url, check(1, value=-12, quote="年差 -12"))
    assert final["version"] == 2
    assert final["checks"][1]["outcome"] == "contradict"
    assert final["state"]["reason"] == "exhausted"
    assert final["state"]["spent"] == pytest.approx(0.08)
    assert post(api, url, retry) == final


def test_bad_evidence_cannot_advance_or_spend(generated):
    api, path, config = generated
    start = post(api, path + "/start", config)
    url = f"{path}/{start['key']}/observe"
    for bad in [
        check(metric=SECOND["metric"]),
        check(unit=SECOND["unit"]),
        check(scope="其他客運"),
        check(period="2025Q2"),
        check(quote="年差 -12"),
        check(error=-1),
        check(published_at="2025-01-01T00:00:00Z"),
        check(published_at="2025-03-30T00:00:00Z"),
        check(published_at="2025-04-12T00:00:00Z"),
        check(obtained_at="2099-01-01T00:00:00Z"),
        check(status="missing", value=None, published_at=None, quote="未揭露"),
        dict(check(), outcome="support"),
    ]:
        assert api.post(url, json=bad).status_code == 422, bad
    assert api.get(path).json()["sessions"] == [start]


@pytest.mark.parametrize(
    ("observation", "decision", "reason"),
    [
        (check(error=12), "inconclusive", "budget"),
        (check(obtained_at="2025-05-02T00:00:00Z"), "inconclusive", "deadline"),
        (
            check(
                status="missing",
                value=None,
                published_at=None,
                quote="未揭露",
                obtained_at=DEADLINE,
            ),
            "missing",
            "deadline",
        ),
    ],
)
def test_unknown_spends_cost_without_updating(generated, observation, decision, reason):
    api, path, config = generated
    if reason == "budget":
        config["budget"] = 0.04
    start = post(api, path + "/start", config)
    url = f"{path}/{start['key']}/observe"
    saved = post(api, url, observation)
    (step,) = saved["checks"]
    assert step["outcome"] == "unknown" and step["decision"] == decision
    state = saved["state"]
    assert state["posterior"] == state["prior"]
    assert state["spent"] == pytest.approx(0.04)
    assert state["remaining"] == pytest.approx(config["budget"] - 0.04)
    assert state["action"] == "stop" and state["reason"] == reason
    assert state["next_id"] is None
    assert api.post(url, json=check(1)).status_code == 409


def test_mcp_retries_share_the_http_ledger(report):
    db, rid, path = report
    model = Model()
    server = create_server(db, model)

    async def workflow():
        async def call(name, **arguments):
            args = {"report_id": rid, "revision": 1, **arguments}
            _, result = await server.call_tool(name, args)
            return result

        async def retry(name, inputs, **kwargs):
            args = {"request_id": f"retry-{name}", "inputs": inputs, **kwargs}
            first = await call(name, **args)
            assert await call(name, **args) == first
            return first

        pool = await retry("unified_generate", {})
        config = configuration(pool)
        preview = await call("unified_preview", inputs=config)
        assert (await call("unified_view"))["sessions"] == []
        start = await retry("unified_start", config)
        assert preview["state"] == start["state"]
        saved = await retry("unified_observe", check(), key=start["key"])
        view = await call("unified_view")
        assert view["sessions"] == [saved] and saved["version"] == 1
        return view

    view = asyncio.run(workflow())
    with TestClient(create_app(db, model)) as api:
        assert api.get(path).json() == view
    assert len(model.calls) == 4


def test_changing_reliability_reverses_the_first_check_or_stops(generated):
    api, path, config = generated

    def preview():
        return post(api, path + "/preview", config)["state"]

    config["budget"] = 0.04
    assert preview()["next_id"] == "C1"
    config["settings"][0]["reliability"] = 0.5
    assert preview()["next_id"] == "C2"
    config["settings"][1]["reliability"] = 0.5
    state = preview()
    assert state["next_id"] is None and state["reason"] == "no_positive_value"
    assert api.get(path).json()["sessions"] == []


def test_identical_event_in_another_revision_cannot_use_pool_or_session(
    report, generated
):
    db, rid, _ = report
    api, path, config = generated
    saved = post(api, path + "/start", config)
    child = db.save_child(rid, 1, db.revision(rid, 1))
    other = path.replace("/revisions/1/", f"/revisions/{child}/")
    view = api.get(other).json()
    assert view["pools"] == view["sessions"] == []
    assert api.post(other + "/start", json=config).status_code == 422
    url = f"{other}/{saved['key']}/observe"
    assert api.post(url, json=check()).status_code == 422
    assert api.get(path).json()["sessions"] == [saved]


def test_live_submission_after_deadline_cannot_be_backdated(generated, monkeypatch):
    api, path, config = generated

    class Clock(datetime):
        current = "2025-02-01T00:00:00Z"

        @classmethod
        def now(cls, tz=None):
            return cls.fromisoformat(cls.current).astimezone(tz)

    monkeypatch.setattr(unified_session, "datetime", Clock)
    config["purpose"] = "live"
    start = post(api, path + "/start", config)
    url = f"{path}/{start['key']}/observe"
    assert api.post(url, json=check()).status_code == 422  # Not yet published.
    Clock.current = "2025-05-02T00:00:00Z"
    saved = post(api, url, check())
    assert saved["checks"][0]["outcome"] == "unknown"
    assert saved["state"]["reason"] == "deadline"
    assert post(api, path + "/start", config) == saved
    assert api.post(path + "/start", json=dict(config, size=1)).status_code == 422


def test_bad_unit_cannot_block_repair_but_percentage_is_valid(report):
    db, rid, _ = report
    model = Model(
        proposal(FIRST),
        proposal(dict(SECOND, unit="?")),
        ABSTAIN,
        proposal(dict(SECOND, metric="能源費占比年差", unit="%")),
        PICK,
    )
    pool = unified_pool.generate(
        db.revision(rid, 1), model, unified_pool.Generate(max_calls=5)
    )
    assert pool["calls"] == len(model.calls) == 5
    assert pool["attempts"][1]["status"] == "invalid"
    assert pool["ready"] and pool["candidates"][1]["route"] == "repair"
    assert pool["candidates"][1]["plan"]["unit"] == "%"


def test_tied_identical_inputs_and_sensitivity_are_visible(generated):
    api, path, config = generated
    config["settings"][1]["reliability"] = config["settings"][0]["reliability"]
    preview = post(api, path + "/preview", config)
    state = preview["state"]
    assert state["next_id"] == "C1"
    assert state["tied_ids"] == ["C1", "C2"]
    no_signal, rare = state["sensitivity"]
    assert no_signal["assumption"] == "no_signal" and no_signal["next_id"] is None
    assert no_signal["net"] == 0
    assert rare["net"] < state["value"] - state["stop"]["utility"]
    assert api.get(path).json()["sessions"] == []
    config["settings"].reverse()
    saved = post(api, path + "/start", config)
    assert saved["state"] == state
    assert saved["key"] == preview["key"]
    after = post(api, path + "/" + saved["key"] + "/observe", check())
    assert after["state"]["tied_ids"] == []
    assert after["state"]["posterior"]["C1"] == pytest.approx(0.9)


def test_live_can_settle_only_the_pending_check_after_deadline(generated, monkeypatch):
    api, path, config = generated

    class Clock(datetime):
        instant = "2025-02-01T00:00:00+00:00"

        @classmethod
        def now(cls, tz):
            return datetime.fromisoformat(cls.instant).astimezone(tz)

    monkeypatch.setattr(unified_session, "datetime", Clock)
    config["purpose"] = "live"
    saved = post(api, path + "/start", config)
    assert saved["state"]["action"] == "ask"
    Clock.instant = "2025-06-01T00:00:00+00:00"
    pending = api.get(path).json()["sessions"][0]["state"]
    assert pending["action"] == "settle" and pending["next_id"] == "C1"
    assert pending["questions"] == pending["sensitivity"] == []
    closed = post(api, path + "/" + saved["key"] + "/observe", check())
    assert closed["checks"][0]["outcome"] == "unknown"
    assert closed["state"]["reason"] == "deadline"
    assert closed["state"]["next_id"] is None


def test_archived_trial_masks_and_two_stage_denominators():
    from research.hypogen2.unified.study import HERE, WRITERS, digest, packets, read

    aliases, sheets = packets()
    assert all(
        len({k[:2] for k, v in aliases.items() if v in {case["id"] for case in sheet}})
        == 8
        for sheet in sheets.values()
    )
    lock = read(HERE / "design_lock.json")
    assert digest(read(HERE / "key.json")) == lock["reference"]
    assert digest(sheets) == lock["packets"]
    assert sorted(WRITERS) == sorted(sheets)
    assert digest(unified_pool.ROUTES) == lock["prompts"]
    assert digest(unified_pool.COMPARE) == lock["choice"]
    r = read(HERE / "results.json")
    assert len(r["votes"]) == len(r["cases"]) == 16
    for k, row in r["cases"].items():
        assert set(row["raw"]) == {
            a
            for a, pair in r["votes"][k].items()
            if all(v["fit"] and v["test"] for v in pair.values())
        }
        assert set(row["passed"]) == set(row["raw"]).intersection(row["kept"])
        assert row["success"]["chosen"] == (row["picked"] in row["passed"])
        if len(row["kept"]) < 2:
            assert row["picked"] is None and row["uniform"] == 0


def test_only_mixed_pools_discriminate_among_non_abstaining_selectors():
    from research.hypogen2.unified.score import HERE, diagnose, read

    result = read(HERE / "results.json")
    audit = diagnose(result)
    groups = audit["groups"]
    assert sorted(k for rows in groups.values() for k in rows) == sorted(
        result["cases"]
    )
    assert groups["mixed_miss"] == ["02b", "04a"]
    assert groups["mixed_hit"] == ["05a"]
    assert audit["mixed_uniform_expected_hits"] == 1
    assert len(groups["all_pass"]) == 8
    assert result["summary"]["uniform_expected_hits"] == 9
