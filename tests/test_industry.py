"""Deterministic, network-free checks of industry discovery through the production entry points."""

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from research.industry.replay import CHIP, HERE, NAMES, archive, compare, demo, outputs, check_v19
from research_app.adapters import AdapterError, ScenarioCodex, with_generation
from research_app.api import create_app
from research_app.auto_intake import AutoInput, to_event
from research_app.auto_questions import AutoBatch
from research_app.competing import ExcerptLink, IndustryReview, Proposal
from research_app.discovery import collect
from research_app.industry import discover, screened_links
from research_app.industry_rules import role_routes
from research_app.mcp_server import create_server
from research_app.research import build_context, build_report
from research_app.schema import Event
from research_app.store import Store

DAY = "2024-10-15T23:59:59Z"


class Empty(ScenarioCodex):
    def __init__(self, links=()):
        self.identity = dict(mode="codex", model="unit", prompt_version=12)
        self.links, self.calls, self.searches = list(links), [], []

    def _generate(self, schema, instruction, data):
        self.calls.append((schema, instruction, data))
        if schema is Proposal:
            return schema(case=None, gap="待查")
        if schema is IndustryReview:
            return schema(
                target="甲廠",
                items=[],
                supply_chain=[],
                trade_opportunities=[],
                business_linkages=[],
                business_linkage_gap="待查",
                links=self.links,
            )
        if issubclass(schema, AutoBatch):
            return schema(
                event_type="事件", target="事件標的", horizon="下季", summary="待核", candidates=[], gaps=[]
            )
        raise AdapterError("captured follow-up")

    def search(self, schema, instruction, data):
        self.searches.append((instruction, data))
        return schema(sources=[], gaps=[]), []


def test_v18_auto_and_followup(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_SEARCH_MODE", "live")
    db, model = Store(tmp_path / "x"), Empty()
    client = TestClient(create_app(db, model))
    payload = dict(text=CHIP, as_of=DAY, max_questions=2)
    off = client.post("/events/auto", json=payload).json()["report_id"]
    assert "industry" not in db.revision(off, 1)["auto_questions"]
    payload["industry"] = True
    active = client.post("/events/auto", json=payload).json()["report_id"]
    assert active != off and not model.searches
    assert client.post("/events/auto", json=payload).json()["report_id"] == active
    assert len(model.calls) == 2 and "industry" in model.calls[-1][-1]
    report = db.revision(active, 1)
    auto = report["auto_questions"]
    routes = auto["industry"]["routes"]
    assert len(auto["selected"]) == 2 and auto["model_candidate_count"] == 0
    assert len(routes) == len({r["relation"] for r in routes}) == 10
    assert all(r["basis"] == "role" and not r["evidence_ids"] for r in routes)
    assert all(r["check"]["question"] in report["markdown"] for r in routes)
    assert not report["hypotheses"] and not report["evidence"] and not auto["verified_sources"]
    missing = next(r for r in routes if r["relation"] == "bottleneck")
    assert missing["check"]["question"] not in [x["question"] for x in auto["selected"]]
    with pytest.raises(AdapterError, match="captured"):
        with_generation(model, "v18").answer(report, missing["check"]["question"])
    stored = model.calls[-1][-1]["stored_research"]
    assert stored["industry"]["paths"] == [missing]
    assert stored["auto_questions"]["selected"] == [missing["check"]]


def test_mcp(tmp_path):
    server = create_server(Store(tmp_path / "db"), with_generation(Empty(), "v18"))
    args = dict(payload=dict(text=CHIP, industry=True, max_questions=1), request_id="industry-case-01")
    response = asyncio.run(server.call_tool("report_auto", args))[1]
    assert len(response["report"]["auto_questions"]["industry"]["routes"]) == 10


@pytest.mark.parametrize("text", [CHIP, "某公司推出自研AI晶片", "Cloud provider unveils its own AI chip"])
def test_chip_coverage(text):
    kinds = {k for k, _, _ in role_routes(text)}
    assert kinds == {
        "substitute",
        "integration",
        "technology",
        "niche",
        "rebound",
        "outsourcing",
        "supply",
        "bargaining",
        "complement",
        "bottleneck",
    }


def test_stop_and_distinct_roles():
    e = to_event(AutoInput(text="今天下午開會。", industry=True))
    auto = build_report(e, with_generation(Empty(), "v18"))["auto_questions"]
    assert auto["action"] == "stop" and auto["industry"]["gaps"] and not auto["industry"]["routes"]
    assert "transfer" in {item[0] for item in role_routes("供應商停線，原料短缺。")}
    assert {item[0] for item in role_routes("競爭同業市占增加")} == {"niche"}
    assert "integration" not in {item[0] for item in role_routes("公司否認自研AI晶片")}


def link(a, b, i, product="零件"):
    return dict(
        source=a,
        destination=b,
        product=product,
        evidence_id=f"S:{i}",
        relation="supply",
        excerpt=f"{a}向{b}供應{product}。",
    )


def document(rows):
    return dict(
        id="S",
        source="https://issuer.example/",
        kind="disclosure",
        published_at=DAY,
        obtained_at=DAY,
        paragraphs={r["evidence_id"].split(":")[1]: r["excerpt"] for r in rows},
    )


def test_three_tiers_cycle_and_cutoff():
    rows = [
        link(a + "廠", b + "廠", i)
        for i, (a, b) in enumerate(["乙甲", "丙乙", "丁丙", "戊丁", "丁乙", "甲丙", "乙己", "庚辛", "壬甲"])
    ]
    rows[4] = link("乙廠", "丁廠", 4)
    rows[-1]["excerpt"] = "壬廠尚未向甲廠供應零件。"
    future = dict(
        document(rows),
        id="future",
        obtained_at="2025-01-01T00:00:00Z",
        paragraphs={"0": "未來公司向甲廠供應零件。"},
    )
    model = Empty([*rows, dict(link("未來公司", "甲廠", 0), evidence_id="future:0")])
    e = Event(event_text="季度業務", as_of=DAY, industry=True, documents=[document(rows), future])
    report = build_report(e, with_generation(model, "v18"))
    graph = report["auto_questions"]["industry"]
    assert report["competition"]["omitted_links"] == 2
    assert len(model.calls) == 6 and graph["gaps"]
    assert "未來公司" not in json.dumps(model.calls[-1][-1], ensure_ascii=False)
    assert model.calls[-1][-1]["industry"]["links"]["excerpt_links"]
    up = [r for r in graph["routes"] if r["lane"] == "supply" and r["basis"] == "mention"]
    assert [r["path"][-1] for r in up] == ["乙廠", "丙廠", "丁廠"]
    assert up[-1]["evidence_ids"] == ["S:0", "S:1", "S:2"] and up[-1]["relation"] == "cascade"
    assert all(len(set(r["path"])) == len(r["path"]) <= 4 for r in graph["routes"])
    assert not any(r["path"][-1] in ["壬廠", "戊廠", "庚廠"] for r in graph["routes"])


@pytest.mark.parametrize(
    "excerpt",
    [
        "乙廠可能向甲廠供應零件。",
        "乙廠未供應甲廠零件。",
        "甲廠向乙廠供應零件。",
        "乙廠與甲廠討論零件。",
        "乙廠向甲廠供應光罩。",
        "乙廠向他廠供應零件。",
    ],
)
def test_quote_gate(excerpt):
    item = ExcerptLink(**dict(link("乙廠", "甲廠", 1), excerpt=excerpt))
    assert screened_links([item], {"S:1": excerpt}) == ([], 1)
    assert screened_links([item], {}) == ([], 1)


def test_declared_edges_are_scoped():
    rows = [link("乙廠", "甲廠", 1), link("丙廠", "乙廠", 2), link("丁廠", "乙廠", 3)]
    edges = [
        dict(
            supplier=r["source"],
            customer=r["destination"],
            product=r["product"],
            evidence_id=r["evidence_id"],
        )
        for r in rows
    ]
    edges[1]["valid_until"] = DAY
    edges[2]["valid_from"] = "2025-01-02T00:00:00Z"
    e = Event(
        event_text="事件", research_target="甲廠", as_of=DAY, documents=[document(rows)], supply_edges=edges
    )
    report = build_context(e)
    assert [r["path"] for r in discover(report)["routes"] if r["basis"] == "mention"] == [["甲廠", "乙廠"]]
    for row in report["evidence"]:
        row["synthetic"] = True
    assert not discover(report)["routes"]


def test_archived_asml():
    graph = demo(archive())["industry"]
    names = [(r["path"][-1], r["relation"]) for r in graph["routes"] if r["basis"] == "mention"]
    assert ("Carl Zeiss SMT", "supply") in names and ("Intel", "demand") in names
    for firm in ("Canon", "Nikon"):
        assert [kind for name, kind in names if name == firm] == ["peer"]
    assert graph["links"]["business_linkages"] and graph["links"]["supply_chain"]


@pytest.mark.parametrize("fail", [False, True])
def test_extra_search_round_and_source_controls(fail):
    class Search(Empty):
        def search(self, schema, instruction, data):
            super().search(schema, instruction, data)
            n = len(self.searches)
            if n == 4 and fail:
                raise AdapterError("timeout")
            urls = [f"https://issuer.example/{n}", "https://issuer.example.invalid/unknown"]
            rows = [dict(url=url, published_on="2024-01-01", summary="公開資訊") for url in urls]
            return schema(sources=rows, gaps=[]), [dict(results=[dict(url=u) for u in urls])]

    event = Event(
        event_text=CHIP,
        industry=True,
        as_of=DAY,
        search_mode="historical_replay",
        search_domains=["issuer.example"],
    )
    model = Search()
    docs, audit = collect(event, model)
    assert len(model.searches) == 4 and len(docs) == 4 - int(fail)
    assert all(d.source.startswith("https://issuer.example/") for d in docs)
    assert "contrary" in model.searches[-1][0] and model.searches[-1][-1]["industry_checks"]
    assert audit["rounds"][-1]["stage"] == "industry_checks"
    if fail:
        assert audit["rounds"][-1]["status"] == "failed"
    assert len(collect(event, Empty(), question="查核")[1]["rounds"]) == 1


def test_frozen_results():
    result = [compare(k) for k in NAMES]
    frozen = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    # The archived outputs stay immutable. Exact fraction checking now rejects
    # one Costco candidate that was supported only by a rounded calculation.
    assert result[:-1] == frozen[:-1]
    old, current = frozen[-1], result[-1]
    assert old["case"] == current["case"] == "Costco"
    removed = "若調價成立，首輪續約率的相對降幅是否已耗盡全部年費漲幅？"
    assert removed in {q["question"] for q in old["before"]}
    assert removed not in {q["question"] for q in current["before"]}
    # Equal-ranked candidates may change display order under the lookup-plan tie-break.
    key = lambda q: (q["rank"], q["question"])
    assert sorted(current["after"], key=key) == sorted(old["after"], key=key)
    assert current["routes"] == old["routes"]
    assert current["dropped"] == [q for q in old["dropped"] if q != removed]
    old_before = [{k: v for k, v in q.items() if k != "rank"} for q in old["before"] if q["question"] != removed]
    new_before = [{k: v for k, v in q.items() if k != "rank"} for q in current["before"]]
    assert sorted(new_before, key=lambda q: q["question"]) == sorted(old_before, key=lambda q: q["question"])
    for r in result:
        assert len(r["after"]) <= r["limit"]
        assert r["before"][0]["question"] in {x["question"] for x in r["after"]}
        assert any(x["origin"] == "role" for x in r["after"])
    for filename, content in outputs().items():
        assert content == (HERE / filename).read_text(encoding="utf-8")


def test_v19_no_rule_can_override_abstention(tmp_path):
    db, model = Store(tmp_path / "db"), Empty()
    client = TestClient(create_app(db, model))
    payload = dict(text=CHIP, as_of=DAY, max_questions=2, industry=True)
    result = client.post("/events/auto?generation=v19", json=payload)
    report = db.revision(result.json()["report_id"], 1)
    auto = report["auto_questions"]
    graph = auto["industry"]
    assert auto["discrimination"] and auto["candidate_count"] == graph["priority_slots"] == 0
    assert len(graph["routes"]) == 10 and auto["action"] == "stop"
    assert not auto["selected"] and not auto["pending"] and not report["perspective_questions"]
    assert "不能單憑指標正負改判" in report["markdown"]
    probe = graph["routes"][0]
    with pytest.raises(AdapterError, match="captured"):
        with_generation(model, "v19").answer(report, probe["check"]["question"])
    stored = model.calls[-1][-1]["stored_research"]
    assert "update" not in probe["check"]
    assert stored["industry"]["paths"] == [probe] and not stored["auto_questions"]["selected"]
    assert check_v19() == json.loads((HERE / "v19.json").read_text(encoding="utf-8"))


def test_legacy_bytes_and_bad_mode(tmp_path):
    event = Event(event_text=CHIP, as_of=DAY)
    assert "industry" not in event.model_dump(mode="json")
    assert "industry" not in event.model_copy(update={"industry": False}).model_dump()
    active = event.model_copy(update={"industry": True}).model_dump(mode="json")
    assert active["industry"]
    client = TestClient(create_app(Store(tmp_path / "db"), Empty()))
    assert client.post("/events?generation=v17", json=active).status_code == 422
    assert client.post("/events/auto", json=dict(text=CHIP, industry="false")).status_code == 422


def test_shared_counterparties_are_not_sales_or_competition():
    rows = [
        link("晶圓廠", "甲廠", 1),
        link("晶圓廠", "乙廠", 2),
        link("甲廠", "雲端商", 3, "處理器"),
        link("模組商", "雲端商", 4, "記憶體"),
    ]
    e = Event(event_text="公告", research_target="甲廠", as_of=DAY, industry=True, documents=[document(rows)])
    auto = build_report(e, with_generation(Empty(rows), "v19"))["auto_questions"]
    named = {r["path"][-1]: r for r in auto["industry"]["routes"] if r["basis"] == "mention"}
    assert {n: r["relation"] for n, r in named.items()} == {
        "晶圓廠": "supply",
        "雲端商": "demand",
        "模組商": "shared_buyer",
        "乙廠": "shared_supplier",
    }
    assert named["乙廠"]["evidence_ids"] == ["S:1", "S:2"]
    assert named["模組商"]["evidence_ids"] == ["S:3", "S:4"]
    assert not auto["selected"]


def test_negation_before_copied_words_and_co_mentions():
    item = ExcerptLink(**link("乙廠", "甲廠", 1))
    assert screened_links([item], {"S:1": "發言人否認" + item.excerpt}) == ([], 1)
    for relation in ("niche", "integration", "complement", "peer", "technology"):
        text = "甲廠與乙廠討論零件。"
        other = item.model_copy(update={"relation": relation, "excerpt": text})
        assert screened_links([other], {"S:1": text}) == ([], 1)
    text = "甲廠與乙廠的零件爭取同一筆預算。"
    peer = item.model_copy(update={"relation": "niche", "excerpt": text})
    assert screened_links([peer], {"S:1": text}) == ([peer.model_dump()], 0)
