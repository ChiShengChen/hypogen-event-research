"""V20 boundary tests. The provider is deterministic and never accesses the network."""

from datetime import datetime

from fastapi.testclient import TestClient
import pytest

from research_app import supply_research, supply_search, supply_signals
from research_app.adapters import AdapterError, ScenarioCodex, with_generation
from research_app.api import create_app
from research_app.competing import Proposal
from research_app.research import build_context
from research_app.schema import Answer, Event, Question
from research_app.store import Store

EVENT = "星澄科技控制器工廠停工，客戶交貨可能延誤。"
PUBLIC = {"text": EVENT, "public_domains": ["issuer.test"]}
CUTOFF = "2024-01-31T05:00:00Z"
API = "/events/auto?generation=v20"


class Provider(ScenarioCodex):
    def __init__(self):
        self.identity = {"mode": "codex", "prompt_version": 12, "model": "offline"}
        self.searches = []
        self.generations = []
        self.fail = False

    def _generate(self, schema, instruction, data):
        self.generations.append(data)
        if schema is Proposal:
            return schema(case=None, gap="缺共同基準")
        assert schema is supply_research.SupplyBatch
        return schema(
            event_type="事件",
            target="星澄科技",
            horizon="本季",
            summary="待核",
            candidates=[],
            paths=[],
            gaps=["待確認具體產品"],
        )

    def search(self, schema, instruction, context):
        self.searches.append(context)
        if self.fail:
            raise AdapterError("offline")
        links = [
            "https://issuer.test/notice",
            "https://issuer.test/hidden",
            "https://issuer.test.fake.test/notice",
            "https://issuer.test/future",
        ]
        rows = [
            dict(url=url, published_on="2021-01-01", summary="星澄科技工廠公告停工範圍。")
            for url in links
        ]
        rows[-1]["published_on"] = "2999-01-01"
        return schema(sources=rows, gaps=[]), [{"results": [{"url": links[i]}]} for i in (0, 2, 3)]

    def answer(self, report, question):
        assert "supply_research" in report
        return Answer(answer="尚待核對", evidence_ids=[], gaps=["控制器型號"])


@pytest.fixture
def app(tmp_path):
    db = Store(tmp_path / "test.db")
    engine = Provider()
    with TestClient(create_app(db, engine)) as client:
        yield client, db, engine


def create(app, data, url=API):
    client, db, _ = app
    response = client.post(url, json=data)
    assert response.status_code == 200, response.text[:400]
    key = response.json()["report_id"]
    return key, db.revision(key, 1)


def event(text=EVENT, **extra):
    return Event.model_validate(
        dict(event_text=text, search_mode="live", search_domains=["issuer.test"], as_of=CUTOFF) | extra
    )


def doc(name, text, **extra):
    return (
        dict(
            id=name,
            kind="disclosure",
            source="https://issuer.test/" + name,
            paragraphs={"a": text},
            published_at=CUTOFF,
            obtained_at=CUTOFF,
        )
        | extra
    )


def test_defaults_cannot_opt_in_v20(app, monkeypatch):
    monkeypatch.setenv("RESEARCH_SEARCH_MODE", "live")
    monkeypatch.setenv("RESEARCH_SEARCH_DOMAINS", "issuer.test")
    _, first = create(app, {"text": EVENT})
    _, second = create(app, {"event_text": EVENT, "as_of": CUTOFF}, "/events?generation=v20")
    for report in first, second:
        assert report["supply_research"]["search"]["status"] == "off"
        assert "供應鏈與瓶頸" in report["markdown"]
        assert not report["evidence"]
    assert not app[2].searches and len(app[2].generations) == 2
    assert app[2].identity["prompt_version"] == 12


@pytest.mark.parametrize(
    "data,url",
    [
        (PUBLIC | {"as_of": CUTOFF}, API),
        ({"url": "https://issuer.test/data", "public_domains": ["issuer.test"]}, API),
        ({"pdf_base64": "YQ==", "public_domains": ["issuer.test"]}, API),
        (PUBLIC | {"public_domains": ["https://issuer.test"]}, API),
        (PUBLIC, "/events/auto?generation=v19"),
    ],
)
def test_no_implicit_permission_or_unsupported_search(app, data, url):
    assert app[0].post(url, json=data).status_code == 422
    assert not app[2].searches and not app[2].generations


def test_lookup_scoping_live_cutoff_and_no_followup_search(app):
    _, db, engine = app
    key, first = create(app, PUBLIC)
    audit = first["supply_research"]["search"]
    assert audit["status"] == "searched" and audit["calls"] == 3 and audit["accepted"] == 1
    assert audit["web_actions"] == 9 and not audit["partial"]
    assert [r["stage"] for r in audit["rounds"]] == ["initial", "follow_up", "supply_chain"]
    assert [r["accepted"] for r in audit["rounds"]] == [1, 0, 0]  # the same page is not admitted twice
    assert "operating_question" not in engine.searches[0]
    assert "各輪採用" in first["markdown"]
    (evidence,) = first["evidence"]
    assert audit["source_ids"] == [evidence["id"]]
    assert evidence["source"] == "https://issuer.test/notice" and evidence["text_format"] == "summary"
    assert datetime.fromisoformat(evidence["obtained_at"]) <= datetime.fromisoformat(first["as_of"])
    assert len(engine.generations) == 5
    result = db.answer_question(
        key, first, Question(parent_revision=1, question="有備援嗎？"), with_generation(engine, "v20")
    )
    assert result["gaps"] and len(engine.searches) == 3
    key2, second = create(app, PUBLIC)
    assert key != key2 and second["evidence"] == first["evidence"]
    cached = second["supply_research"]["search"]
    assert (
        cached["status"] == "hit"
        and cached["calls"] == cached["web_actions"] == 0
        and cached["accepted"] == 1
    )
    _, third = create(app, PUBLIC | {"public_domains": ["different.test"]})
    assert not third["evidence"] and third["supply_research"]["search"]["status"] == "empty"
    _, fourth = create(app, PUBLIC | {"public_domains": ["different.test"]})
    assert fourth["supply_research"]["search"]["status"] == "negative_hit"
    assert len(engine.searches) == 6
    _, private = create(app, {"text": EVENT})
    assert not private["evidence"] and len(engine.searches) == 6


def test_failure_does_not_poison_cache(app):
    engine = app[2]
    engine.fail = True
    _, failed = create(app, PUBLIC)
    assert failed["supply_research"]["search"]["status"] == "failed" and not failed["evidence"]
    engine.fail = False
    assert create(app, PUBLIC)[1]["supply_research"]["search"]["status"] == "searched"
    assert len(engine.searches) == 4  # one failed call, then three rounds


def test_fixed_history_and_cache_are_separate(app):
    create(app, PUBLIC)
    for mode, status in [("historical_replay", "history"), ("live", "past_cutoff")]:
        _, report = create(
            app,
            event("【使用者貼上文字，來源待核對。】\n" + EVENT, search_mode=mode).model_dump(
                mode="json"
            ),
            "/events?generation=v20",
        )
        assert report["supply_research"]["search"]["status"] == status and not report["evidence"]
    assert len(app[2].searches) == 3


@pytest.mark.parametrize(
    "text,status",
    [
        ("公司公告下季董事會日期。", "quiet"),
        ("公司否認停工。", "quiet"),
        ("No production halt reported.", "quiet"),
        ("缺料已解除。", "quiet"),
        ("甲廠為單一供應商。", "gap"),
        ("改用競品的技術路線。", "gap"),
        ("晶圓廠良率下降。", "gap"),
        ("本月訂單需求 120 件，組裝產能 100 件，測試產能 80 件。", "local"),
    ],
)
def test_local_plan(text, status):
    assert supply_search.plan(event(text))["status"] == status


def test_no_late_or_simulated_proof():
    match = "星澄科技控制器工廠停工，庫存可用 5 天，復工日未定。"
    hidden = [
        doc("late", match, obtained_at="2024-02-01T00:00:00Z"),
        doc("sim", match, synthetic=True),
        doc("plan", match, kind="scenario"),
        doc("unrelated", "其他公司庫存 5 天即將復工。"),
    ]
    target = {"research_target": "星澄科技"}
    assert supply_search.plan(event(documents=hidden, **target))["status"] == "gap"
    assert (
        supply_search.plan(event(documents=hidden + [doc("uncertain", match)], **target))["status"]
        == "gap"
    )
    match = match.replace("復工日未定", "預計 3 天後復工")
    assert (
        supply_search.plan(event(documents=hidden + [doc("real", match)], **target))["status"]
        == "covered"
    )


def test_dated_evidenced_links_only_and_no_cycles():
    documents = [
        doc("first", "甲廠供應乙廠鏡片。"),
        doc("second", "乙廠供應丙廠相機。"),
        doc("future", "丁廠供應甲廠零件。", obtained_at="2024-02-01T00:00:00Z"),
    ]
    a = dict(supplier="甲廠", customer="乙廠", product="鏡片", evidence_id="first:a")
    b = dict(supplier="乙廠", customer="丙廠", product="相機", evidence_id="second:a")
    c = dict(supplier="丁廠", customer="甲廠", product="零件", evidence_id="future:a")
    edges = [
        a,
        b,
        a,
        a | {"product": "電池"},
        c,
        b | {"supplier": "丙廠", "customer": "乙廠", "valid_until": CUTOFF},
    ]
    packet = supply_signals.packet(build_context(event(documents=documents, supply_edges=edges)))
    assert len(packet["edges"]) == 2
    chains = supply_signals.chains(packet["edges"], "丙廠")
    assert len(chains) == 2 and chains[0]["evidence_ids"] == ["first:a", "second:a"]
    assert "是否使用鏡片" in chains[0]["question"]
    assert not supply_signals.chains(packet["edges"], "丁廠")
    back = a | {"supplier": "乙廠", "customer": "甲廠"}
    assert len(supply_signals.chains([a, back], "")) == 2


def test_screen_requires_a_common_source_and_distinct_mechanisms():
    packet = supply_research.packet(
        build_context(
            event(documents=[doc("first", "甲廠供應乙廠鏡片。"), doc("second", "丙廠供應相機。")])
        ),
        2,
    )
    path = dict(
        signal="甲廠供應乙廠",
        actor="甲廠",
        affected="乙廠",
        product="鏡片",
        evidence_ids=["first:a"],
        mechanism="交貨縮減",
        rival="需求減少",
    )
    assert not supply_research.screen(path, packet)
    for edit in (
        dict(evidence_ids=["late:a"]),
        dict(actor="丙廠", evidence_ids=["first:a", "second:a"]),
        dict(rival="交貨縮減"),
        dict(signal="誤引的文字"),
        dict(product="雷射"),
        dict(mechanism="增加 95%"),
        dict(mechanism="少交 400 件"),
    ):
        assert supply_research.screen(path | edit, packet)


def test_mcp_auto_once_and_compact_snapshot(tmp_path):
    import asyncio
    from research_app.mcp_server import create_server

    engine = Provider()
    db = Store(tmp_path / "test.db")
    server = create_server(db, engine, inbox=tmp_path / "input", jobs=tmp_path / "tasks")

    async def call():
        _, data = await server.call_tool(
            "report_auto", dict(payload=PUBLIC, generation="v20", request_id="v20-routing-cache")
        )
        return data

    result = asyncio.run(call())
    assert result["report"]["supply_research"]["search"]["status"] == "searched"
    assert asyncio.run(call())["report_id"] == result["report_id"]
    assert len(engine.searches) == 3


def test_disallow_mixed_search_policies(app):
    """V18/19 historical industry research must never add a second search to V20."""
    client, _, engine = app
    assert client.post(API, json=PUBLIC | {"industry": True}).status_code == 422
    assert client.post("/events/auto?generation=v19", json=PUBLIC | {"industry": True}).status_code == 422
    structured = event(industry=True).model_dump(mode="json")
    assert client.post("/events?generation=v20", json=structured).status_code == 422
    assert not engine.searches and not engine.generations


def test_every_opted_in_event_is_collected_without_a_keyword(app):
    assert supply_search.plan(event("Acme Opens a Restaurant"))["status"] == "quiet"
    _, report = create(app, {"text": "Acme Opens a Restaurant", "public_domains": ["issuer.test"]})
    audit = report["supply_research"]["search"]
    assert audit["status"] == "searched" and audit["accepted"] == 1 and len(app[2].searches) == 3


def test_production_uses_the_tested_follow_up_instruction(app, monkeypatch):
    seen = []
    original = Provider.search
    monkeypatch.setattr(Provider, "search", lambda self, schema, instruction, context: (
        seen.append(instruction), original(self, schema, instruction, context))[1])
    assert Provider.supports_business_linkages
    create(app, PUBLIC)
    assert "another named business" not in seen[1] and "supplemental notice" in seen[1]


def test_gap_rule_can_be_restored_and_does_not_share_results(app, monkeypatch):
    create(app, PUBLIC)
    monkeypatch.setenv("RESEARCH_V20_COLLECTION", "gap")
    _, report = create(app, PUBLIC)
    audit = report["supply_research"]["search"]
    assert audit["status"] == "searched" and audit["calls"] == 1 and "rounds" not in audit
    assert app[2].searches[-1]["operating_question"] == audit["focus"] and len(app[2].searches) == 4
    _, quiet = create(app, {"text": "Acme Opens a Restaurant", "public_domains": ["issuer.test"]})
    assert quiet["supply_research"]["search"]["status"] == "quiet" and len(app[2].searches) == 4


def test_unknown_collection_mode_is_reported(app, monkeypatch):
    monkeypatch.setenv("RESEARCH_V20_COLLECTION", "always")
    assert app[0].post(API, json=PUBLIC).status_code == 502 and not app[2].searches


def test_a_late_failure_keeps_earlier_sources_and_is_retried_soon(app, monkeypatch):
    from datetime import timedelta
    from research_app import supply_cache

    original = Provider.search

    def second_round_fails(self, schema, instruction, context):
        if len(self.searches) == 1:
            self.searches.append(context)
            raise AdapterError("offline")
        return original(self, schema, instruction, context)

    monkeypatch.setattr(Provider, "search", second_round_fails)
    _, report = create(app, PUBLIC)
    audit = report["supply_research"]["search"]
    assert audit["partial"] and audit["accepted"] == 1 and len(report["evidence"]) == 1
    assert [r.get("status") for r in audit["rounds"]] == [None, "failed"] and "中途失敗" in audit["reason"]
    kept = datetime.fromisoformat(audit["expires_at"]) - datetime.fromisoformat(audit["cached_at"])
    assert kept == supply_cache.NEGATIVE_TTL and supply_cache.LEASE > timedelta(seconds=3 * 120)


def test_present_cutoff_no_longer_drops_every_source():
    from datetime import timezone
    from research_app import discovery

    now = event(as_of=datetime.now(timezone.utc).isoformat())
    assert discovery.collect(now, Provider())[0] == []  # a fixed cutoff still holds
    assert len(discovery.collect(now, Provider(), live_now=True)[0]) == 1
    with pytest.raises(ValueError):
        discovery.collect(now.model_copy(update={"search_mode": "historical_replay"}), Provider(), live_now=True)
