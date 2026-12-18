"""Exercise P4 with a synthetic event and an offline model double."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from research_app import contrast, mechanism_discovery
from research_app.adapters import AdapterError, Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.enrichment import digest
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

EVENT = "晴川水務本季售價不變。暴雨後進水濁度持續升高，場方啟用新濾材。"
TRACE = {
    "clue": "進水濁度持續升高",
    "switch_if": "若進水穩定而供電受限，應改查抽水設備能否運轉。",
    "alternative_metric": "泵浦停機時數年差",
}
PROPOSAL = {
    **TRACE,
    "metric": "每噸淨水所需反洗水量年差",
    "unit": "公升",
    "baseline": "同座淨水場上年同季每噸淨水所需的反洗水量",
    "upper_mechanism": "高濁度造成濾床堵塞",
    "upper_reason": "濾床堵塞使反洗更頻繁，單位反洗耗水高於上年。",
    "lower_mechanism": "新濾材的容污能力主導",
    "lower_reason": "反洗間隔拉長，單位反洗耗水低於上年。",
    "source": "淨水場操作日誌和水表紀錄",
    "assumption": "前後期淨水品質標準相同",
    "confounder": "流量計校正可能造成讀值落差",
}
DEADLINE = "2025-05-01T00:00:00Z"


class Recorder(Fixture):
    def __init__(self, proposal=PROPOSAL):
        self.proposal = proposal
        self.requests = []

    def _generate(self, schema, prompt, data):
        self.requests.append((prompt, data))
        if isinstance(self.proposal, Exception):
            raise self.proposal
        return schema(proposal=self.proposal, gap="" if self.proposal else "線索不足")


@pytest.fixture
def state(tmp_path):
    store = Store(tmp_path / "db")
    event = Event(
        event_text=EVENT,
        research_target="晴川水務",
        research_horizon="2025Q1",
        as_of="2025-01-01T00:00:00Z",
    )
    rid = store.create(event, Fixture())["report_id"]
    return store, rid, f"/reports/{rid}/revisions/1/forecast-translation/contrast"


def test_discovery_uses_only_the_original_event_and_context(state):
    db, rid, _ = state
    report = db.revision(rid, 1)
    secret = "禁止外送的情境與舊查證"
    report.update(
        world_memory={"leads": [secret]},
        evidence=[{"quote": secret}],
        forecast_translation={"cards": []},
        hypotheses=[secret],
        earnings={"notes": secret},
    )
    model = Recorder()
    draft = mechanism_discovery.generate(report, model)
    assert draft["method"] == "discovery"
    assert draft["calls"] == len(model.requests) == 1
    prompt, data = model.requests[0]
    assert secret not in prompt
    assert data == {"event": EVENT, "issuer": "晴川水務", "period": "2025Q1"}
    assert draft["trace"] == TRACE == draft["plan"]["discovery"]
    assert draft["card_id"] == draft["plan"]["card_id"] == "P4"
    assert draft["plan"]["metric"] == PROPOSAL["metric"]
    assert draft["plan"]["direct"] is False and draft["plan"]["confirmed"] is False


@pytest.mark.parametrize(
    "change",
    [
        {"clue": "據報濁度上升"},
        {"clue": "濁度"},
        {"switch_if": " "},
        {"alternative_metric": PROPOSAL["metric"] + "！"},
        {"upper_mechanism": PROPOSAL["lower_mechanism"]},
        {"upper_reason": PROPOSAL["lower_reason"]},
        {"baseline": "同場去年每噸耗水 998 公升"},
        {"switch_if": "若電價上漲 28%"},
        {"extra": "未允許的欄位"},
    ],
)
def test_invalid_generation_does_not_switch_to_a_template(state, change):
    db, rid, _ = state
    model = Recorder(PROPOSAL | change)
    result = mechanism_discovery.generate(db.revision(rid, 1), model)
    assert result["calls"] == len(model.requests) == 1
    assert result["method"] == "abstain" and result["plan"] is None
    assert result["fallback"]


@pytest.mark.parametrize(
    ("adapter", "calls"),
    [
        (Fixture(), 0),
        (Recorder(None), 1),
        (Recorder(AdapterError("sensitive diagnostic")), 1),
    ],
)
def test_no_model_or_usable_reply_leaves_no_record(state, adapter, calls):
    db, _, path = state
    with TestClient(create_app(db, adapter)) as api:
        reply = api.post(path + "/discover", json={}).json()
        assert reply["calls"] == calls
        assert reply["method"] == "abstain" and reply["plan"] is None
        assert reply["fallback"] and "sensitive diagnostic" not in str(reply)
        assert api.get(path).json()["records"] == []


def test_empty_event_never_reaches_the_adapter():
    model = Recorder()
    result = mechanism_discovery.generate({"event_text": "  "}, model)
    assert result["method"] == "abstain" and not result["calls"]
    assert result["plan"] is None and not model.requests


def test_simultaneous_proposal_and_gap_cannot_advance(state):
    db, rid, _ = state

    class Contradiction(Recorder):
        def _generate(self, schema, prompt, data):
            answer = super()._generate(schema, prompt, data)
            return answer.model_copy(update={"gap": "事件不足以區分這兩個原因"})

    model = Contradiction()
    result = mechanism_discovery.generate(db.revision(rid, 1), model)
    assert result["method"] == "abstain" and result["plan"] is None
    assert len(model.requests) == 1


def test_no_user_supplied_prompt_or_measurement_menu(state):
    db, _, path = state
    model = Recorder()
    with TestClient(create_app(db, model)) as api:
        assert api.get(path).is_success
        for body in [
            {"event": "替代事件"},
            {"prompt": "只查價格"},
            {"menu": ["價格"]},
            {"card_id": "F1"},
        ]:
            assert api.post(path + "/discover", json=body).status_code == 422
        assert not model.requests


def test_preview_and_registration_recheck_trace_and_event_binding(state):
    db, _, path = state
    with TestClient(create_app(db, Recorder())) as api:
        draft = api.post(path + "/discover", json={}).json()
        data = api.get(path).json()
        assert data["records"] == []
        plan = draft["plan"] | {"deadline": DEADLINE}
        assert not api.post(path + "/preview", json=plan).json()["ready"]
        plan.update(direct=True, confirmed=True)
        assert api.post(path + "/preview", json=plan).json()["ready"]
        legacy = data["drafts"][0]["plan"] | {
            "direct": True,
            "confirmed": True,
            "deadline": DEADLINE,
        }
        assert api.post(path + "/preview", json=legacy).json()["ready"]
        for invalid in [
            plan | {"discovery": None},
            plan | {"discovery": TRACE | {"clue": "公司宣布已停水"}},
            plan | {"original_sha256": "0" * 64},
            plan | {"metric": TRACE["alternative_metric"]},
            plan | {"baseline": "原水成本上升 30%"},
            plan | {"discovery": TRACE | {"switch_if": "如果電價調升 36%"}},
            legacy | {"discovery": TRACE},
        ]:
            check = api.post(path + "/preview", json=invalid)
            assert check.status_code == 422 or (
                check.is_success and not check.json()["ready"]
            )
            assert api.post(path + "/register", json=invalid).status_code == 422
        assert not api.get(path).json()["records"]


def test_matching_quote_alone_cannot_move_a_draft_to_a_different_event(state):
    db, rid, _ = state
    report = db.revision(rid, 1)
    draft = mechanism_discovery.generate(report, Recorder())
    plan = contrast.Plan.model_validate(draft["plan"])
    for update in [
        {"event_text": EVENT.replace("不變", "調漲")},
        {"target": "其他水務"},
        {"horizon": "2026Q1"},
    ]:
        with pytest.raises(EarningsError):
            contrast.preview(report | update, plan)


def test_optional_trace_preserves_preexisting_p3_keys(state):
    db, rid, path = state
    with TestClient(create_app(db, Recorder())) as api:
        legacy = api.get(path).json()["drafts"][0]["plan"]
        assert "discovery" not in legacy
        legacy.update(direct=True, confirmed=True, deadline="2025-05-01T00:00:00+00:00")
        expected = digest(["P3", rid, 1, legacy | {"period_end": None}])
        saved = api.post(path + "/register", json=legacy).json()
        assert "discovery" not in saved["plan"]
        assert saved["key"] == expected
        assert (
            api.post(path + "/register", json=legacy | {"discovery": None}).json()
            == saved
        )


def test_mcp_discovery_retry_http_register_and_one_observation(state):
    db, rid, path = state
    model = Recorder()
    server = create_server(db, model)

    async def generate():
        args = {"report_id": rid, "revision": 1, "request_id": "discover-contrast-p4"}
        _, first = await server.call_tool("forecast_discover", args)
        _, retry = await server.call_tool("forecast_discover", args)
        assert first == retry
        return first["plan"]

    plan = asyncio.run(generate())
    with TestClient(create_app(db, model)) as api:
        assert not api.get(path).json()["records"]
        plan.update(direct=True, confirmed=True, deadline=DEADLINE)
        saved = api.post(path + "/register", json=plan).json()
        assert saved["plan"]["discovery"] == TRACE
        url = path + "/" + saved["key"] + "/resolve"
        observation = {
            **{k: plan[k] for k in ("scope", "period", "metric", "unit")},
            "source": "淨水場操作日誌",
            "quote": "反洗耗水年差 +12 公升",
            "status": "observed",
            "value": 12,
            "published_at": "2025-04-10T08:00:00Z",
            "obtained_at": "2025-04-11T08:00:00Z",
        }
        wrong = observation | {"metric": TRACE["alternative_metric"]}
        assert api.post(url, json=wrong).status_code == 422
        closed = api.post(url, json=observation).json()
        assert closed["result"]["decision"] == "upper"
        assert closed["plan"]["discovery"] == TRACE
        other = observation | {"value": -12, "quote": "反洗耗水年差 -12 公升"}
        assert api.post(url, json=other).status_code == 422
        assert api.get(path).json()["records"] == [closed]
    assert len(model.requests) == 1


@pytest.mark.parametrize(
    "header",
    [
        "使用者貼上文字，來源待核對。",
        "上傳 PDF，文字擷取結果待核對。尚未公開的底稿.pdf",
        "公告網址，內容待核對。取得時間 2025-01-01T00:00:00+00:00\nhttps://example.org/report?private=value",
    ],
)
def test_intake_metadata_is_neither_model_input_nor_an_eligible_clue(state, header):
    db, rid, _ = state
    report = {**db.revision(rid, 1), "event_text": f"【{header}】\n{EVENT}"}
    model = Recorder()
    assert mechanism_discovery.generate(report, model)["method"] == "discovery"
    assert model.requests[0][1]["event"] == EVENT
    wrong = Recorder(PROPOSAL | {"clue": header[:6]})
    assert mechanism_discovery.generate(report, wrong)["method"] == "abstain"


def test_registration_rejects_a_different_issuer_period_or_nontext(state):
    db, _, path = state
    with TestClient(create_app(db, Recorder())) as api:
        assert api.get(path).json()["event_body"] == EVENT
        p = api.post(path + "/discover", json={}).json()["plan"]
        p.update(direct=True, confirmed=True, deadline=DEADLINE)
        for change in [
            {"period": "2030Q1"},
            {"scope": "另一家公司"},
            {"source": "!!!"},
            {"unit": "*"},
            {"metric": "?"},
            {"period_end": "2025-04-01"},
            {
                "purpose": "live",
                "deadline": "2099-04-28T00:00:00Z",
                "period_end": "2099-03-31",
            },
        ]:
            assert api.post(path + "/register", json=p | change).status_code == 422
        valid = p | {
            "scope": "晴川水務 · 南區",
            "unit": "%",
            "period_end": "2025-03-31",
        }
        assert api.post(path + "/preview", json=valid).json()["ready"]
        assert not api.get(path).json()["records"]


def test_unspecified_issuer_and_period_can_be_completed(state):
    db, rid, _ = state
    report = {
        **db.revision(rid, 1),
        "target": "由事件與可見證據識別",
        "horizon": "依事件與可見證據識別",
    }
    p = mechanism_discovery.generate(report, Recorder())["plan"]
    p.update(direct=True, confirmed=True, deadline=DEADLINE, period_end="2025-03-31")
    assert not contrast.preview(report, contrast.Plan(**p))["ready"]
    p.update(scope="晴川水務", period="2025年第一季")
    assert contrast.preview(report, contrast.Plan(**p))["ready"]
