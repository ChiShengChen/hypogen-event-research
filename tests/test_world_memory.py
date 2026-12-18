"""Cross-event isolation, production request caching and end-to-end follow-ups."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from research.hypogen2 import memory_replay as demo
from research_app import causal_graph, causal_session, world_memory
from research_app.api import create_app
from research_app.auto_intake import AutoInput, to_event
from research_app.enrichment import digest
from research_app.store import Store
from tests.test_supply_research import API, EVENT, Provider


@pytest.fixture
def db(tmp_path):
    return Store(tmp_path / "memory.db")


def read(db, event, **options):
    return demo.publish(db, event, **options)["world_memory"]


def optical():
    return demo.disclosure("北辰光學", "辰星設備", "鏡片")


def test_archive_pairs_reproduce():
    rows = demo.run()
    assert (
        json.loads((Path(demo.HERE) / "memory_results.json").read_text(encoding="utf8"))
        == rows
    )
    assert [v["direct_links"] for v in rows["archived_summaries"]] == [3, 1, 0, 0]
    assert [v["kind"] for v in rows["archived_summaries"][0]["additional"]] == [
        "split",
        "relation",
    ]
    assert not any(v["additional"] for v in rows["time_controls"])
    for case, kind in (
        ("simulated_eps_hit_then_refuted", "refuted"),
        ("simulated_eps_hit_then_supported", "supported"),
    ):
        earlier, later = rows[case]
        assert earlier["lessons"] == ["eps_hit_unverified"]
        assert later["lessons"] == ["eps_hit_" + kind]
        assert earlier["additional"][0]["kind"] == "unknown"
        assert later["additional"][0]["kind"] == kind
        assert (
            earlier["additional"][0]["question"] != later["additional"][0]["question"]
        )


def test_default_off_backfill_and_strict_cutoff(db):
    archive = optical()
    row = demo.publish(db, archive)
    assert "world_memory" not in row and "world_memory" not in archive.model_dump()
    assert row == demo.publish(db, archive.model_copy(update={"world_memory": "off"}))
    with db.connection() as conn:
        conn.execute("DROP TABLE world_clock")
    before = datetime.now(UTC)
    migrated = Store(db.path)
    after = datetime.now(UTC)
    for stamp in [demo.LATER, before]:
        assert (
            read(migrated, demo.follow("辰星設備", mode="local", date=stamp))["leads"]
            == []
        )
    memory = read(migrated, demo.follow("辰星設備", mode="local", date=after))
    assert (
        len(memory["leads"]) == 1
        and datetime.fromisoformat(memory["links"][0]["stored_at"]) >= before
    )
    assert memory["fingerprint"] == digest(
        {k: v for k, v in memory.items() if k != "fingerprint"}
    )
    assert not read(migrated, demo.follow("辰星設備", date=archive.as_of))["leads"]
    assert not read(migrated, demo.follow("辰星設備"), baseline_event_at=archive.as_of)[
        "leads"
    ]


def test_cache_changes_only_with_relevant_memory_and_omits_self(db):
    q = demo.follow("辰星設備")
    cold = demo.publish(db, q)
    demo.publish(db, demo.disclosure("另一家供應商", "另一家客戶", "鏡片"))
    assert demo.publish(db, q) == cold
    source = demo.publish(db, optical())
    new = demo.publish(db, q)
    assert new["report_id"] != cold["report_id"]
    assert new["world_memory"]["links"][0]["report_id"] == source["report_id"]
    assert demo.publish(db, q) == new
    copy = to_event(
        AutoInput(
            text="北辰光學 向辰星設備供應鏡片。",
            as_of=demo.LATER,
            world_memory="replay",
        )
    )
    assert (
        read(
            db,
            copy.model_copy(
                update={"research_target": "辰星設備", "perspective_count": 0}
            ),
        )["leads"]
        == []
    )
    assert not read(db, demo.follow("辰星設備二廠"))["links"]
    future = demo.follow("辰星設備", date="2099-01-01T00:00:00Z")
    assert demo.publish(db, future) == demo.publish(db, future)


def test_secondary_path_uses_both_revisions_and_invalidates_cached_one_hop(db):
    supplier = demo.publish(db, optical())
    current = demo.follow("辰星設備")
    direct = demo.publish(db, current)
    materials = demo.publish(db, demo.disclosure("星河材料", "北辰光學", "光學玻璃"))
    joined = demo.publish(db, current)
    assert direct["report_id"] != joined["report_id"]
    leads = joined["world_memory"]["leads"]
    assert len(leads) == 2
    assert (
        leads[1]["route"] == "chain" and leads[1]["report_id"] == supplier["report_id"]
    )
    assert leads[1]["via_reference"]["report_id"] == materials["report_id"]
    assert not leads[1]["evidence_ids"]
    assert all(r["report_id"] in joined["markdown"] for r in (materials, supplier))
    assert read(db, demo.follow("星河材料"))["leads"][1]["route"] == "chain"
    # A correction supersedes the source link but doesn't rewrite a published report.
    db.save_child(materials["report_id"], 1, {**materials, "supply_edges": []})
    assert read(db, current)["leads"] == direct["world_memory"]["leads"]
    assert db.revision(joined["report_id"], 1) == joined


def test_no_cycle_or_spurious_chain(db):
    demo.publish(db, optical())
    demo.publish(db, demo.disclosure("辰星設備", "北辰光學", "機具"))

    assert all(
        "via_reference" not in q for q in read(db, demo.follow("辰星設備"))["leads"]
    )


def test_ledger_belongs_to_forecast_issuer_survives_revision_and_stays_out_of_live(db):
    rid, plan, key = demo.register_gpu(db, target="雲端客戶")
    causal_session.update(
        db,
        rid,
        1,
        key,
        causal_session.Update(
            version=0, finding=demo.study.observation(plan, "migration", 2)
        ),
    )
    db.save_child(rid, 1, db.revision(rid, 1))
    instant = datetime.now(UTC)
    assert not read(db, demo.follow("雲端客戶", date=instant))["lessons"]
    assert not read(db, demo.follow(demo.GPU, date=instant, mode="local"))["lessons"]
    row = read(db, demo.follow(demo.GPU, date=instant))
    (lesson,) = row["lessons"]
    assert lesson["revision"] == 1 and lesson["issuer"] == demo.GPU
    assert row["leads"][0]["node_id"] == "migration"
    assert row["leads"][0]["kind"] == "refuted"


def test_v25_local_graph_and_child_card_stability(db, monkeypatch):
    monkeypatch.setenv("RESEARCH_V25_MODE", "local")
    demo.publish(db, optical())
    q = demo.follow("辰星設備")
    report = demo.publish(db, q)
    card = report["forecast_translation"]["cards"][-1]
    assert card["origin"] == "memory" and card["status"] == "needs_inputs"

    class Never:
        def _generate(self, *_):
            pytest.fail("Historical leads must be processed locally")

    item = causal_graph.generate(report, card, Never())
    assert item["calls"] == 0 and item["fallback"] == "local_memory"
    assert report["v25"]["items"][-1] == item
    assert demo.publish(db, q) == report
    rid = report["report_id"]
    same = db.save_child(rid, 1, report)
    assert db.revision(rid, same)["world_memory"] == report["world_memory"]
    changed = db.save_child(rid, 1, dict(report, target="別家公司"))
    child = db.revision(rid, changed)
    assert "world_memory" not in child and all(
        c["origin"] != "memory" for c in child["forecast_translation"]["cards"]
    )


def test_v20_auto_adds_one_fixed_hint_no_historical_text_or_extra_call(db):
    source = demo.publish(db, demo.disclosure("私人供應端", "星澄科技", "獨有鏡片"))
    adapter = Provider()
    with TestClient(create_app(db, adapter)) as client:
        for mode in ("off", "replay"):
            r = client.post(
                API, json={"world_memory": mode, "text": EVENT, "as_of": demo.LATER}
            )
            assert r.status_code == 200, r.text
        report = db.revision(r.json()["report_id"], 1)
    a, b = adapter.generations
    assert not adapter.searches
    assert b == {**a, "research_guidance": [world_memory.GUIDES["relation"]]}
    assert not any(
        t in json.dumps(b, ensure_ascii=False)
        for t in ("私人供應端", "獨有鏡片", source["report_id"])
    )
    assert report["world_memory"]["prompt_guidance"] == b["research_guidance"]
    assert "私人供應端" in report["world_memory"]["leads"][0]["question"]
    assert report["evidence"] == []
    snapshot = world_memory.snapshot(db, demo.follow("星澄科技"), datetime.now(UTC))
    assert snapshot.hints(None, "星澄科技與私人供應端") == []
    assert snapshot.hints(None, "另一家相似的公司") == []
    assert snapshot.hints(None, EVENT) == [world_memory.GUIDES["relation"]]


def test_live_registered_check_has_an_inclusive_insertion_boundary(db, monkeypatch):
    class Clock(datetime):
        @classmethod
        def now(cls, tz):
            return cls.at.astimezone(tz)

    monkeypatch.setattr(causal_session, "datetime", Clock)
    monkeypatch.setattr(world_memory, "datetime", Clock)
    Clock.at = datetime(2024, 10, 1, tzinfo=UTC)
    rid, plan, _ = demo.register_gpu(db)
    live = plan.model_copy(update={"purpose": "live"})
    key = causal_session.register(db, rid, 1, live)["id"]
    Clock.at = datetime(2025, 2, 1, tzinfo=UTC)
    causal_session.update(
        db,
        rid,
        1,
        key,
        causal_session.Update(
            version=0, finding=demo.study.observation(live, "migration", 2)
        ),
    )
    early = demo.follow(demo.GPU, date="2025-01-31T23:59:59.999999Z", mode="local")
    exact = demo.follow(demo.GPU, date="2025-02-01T08:00:00+08:00", mode="local")
    assert not read(db, early)["lessons"]
    row = read(db, exact)
    assert [r["purpose"] for r in row["lessons"]] == ["live"]
    assert row["leads"][0]["kind"] == "refuted"
