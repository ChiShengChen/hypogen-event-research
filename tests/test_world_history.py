"""The history used by a new question is bounded by what had actually been seen."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from research.industry.forecast.v25 import study
from research_app import causal_graph, causal_model, causal_session
from research_app.adapters import Fixture
from research_app.schema import Event
from research_app.store import Store
from research_app.world_history import lessons

FIRST = datetime(2025, 2, 1, tzinfo=UTC)
TICK = timedelta(microseconds=1)


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    class Clock(datetime):
        @classmethod
        def now(cls, tz):
            return cls.at.astimezone(tz)

    monkeypatch.setattr(causal_session, "datetime", Clock)
    store = Store(tmp_path / "world.sqlite")
    event = Event(event_text="自研 ASIC 與 GPU 淨價", research_target="GPU", as_of="2024-09-30T12:00:00Z")
    rid = store.create(event, Fixture())["report_id"]
    draft = causal_graph.drafts(store.revision(rid, 1))[0]
    plan = study.gpu().model_copy(update={k: draft[k] for k in ("card_id", "original_sha256")})

    def register(*observations, purpose="live"):
        Clock.at = datetime(2024, 10, 1, tzinfo=UTC)
        entry = causal_session.register(store, rid, 1, plan.model_copy(update={"purpose": purpose}))
        for i, item in enumerate(observations):
            Clock.at = FIRST + i * TICK
            field = "actual" if isinstance(item, causal_model.Actual) else "finding"
            update = causal_session.Update(version=i, **{field: item})
            entry = causal_session.update(store, rid, 1, entry["id"], update)
        return entry["id"]

    return store, rid, plan, register


def hit(plan):
    return causal_model.Actual(
        key=plan.baseline.key, eps="0.92", source="非公開來源", quote="實績摘錄 0.92", **study.SIM
    )


def test_registration_only_and_future_rows_do_not_enter_even_in_replay(ledger):
    store, rid, plan, register = ledger
    register()
    replay = register(hit(plan), purpose="historical_replay")
    with store.connection() as db:
        db.execute(
            "INSERT INTO earnings_log VALUES (?,?,?,?,?,?)",
            (rid, 1, "v25_update", replay + ":1", (FIRST + TICK).isoformat(), "invalid JSON"),
        )
        db.execute("PRAGMA query_only = ON")
        assert lessons(db, rid, 1, FIRST) == []
        assert lessons(db, rid, 1, FIRST - TICK, replay=True) == []
        assert lessons(db, rid, 2, FIRST, replay=True) == []
        [row] = lessons(db, rid, 1, datetime.fromisoformat("2025-02-01T08:00:00+08:00"), replay=True)
    assert row["key"] == replay and row["purpose"] == "historical_replay"
    assert row["status"] == "eps_hit_unverified" and row["mechanism"] == "unverified"
    assert row["label"] == "EPS 命中 · 主因待查"
    assert all(c["status"] == "unknown" and not c["observed"] for c in row["checks"])
    raw = json.dumps(row, ensure_ascii=False, allow_nan=False)
    assert all(
        secret not in raw for secret in ("非公開來源", "實績摘錄", "0.92", "diluted_shares", "baseline")
    )


def test_filtered_observations_cannot_reenter_via_cumulative_state(ledger):
    store, rid, plan, register = ledger
    later = FIRST + timedelta(days=1)
    actual = hit(plan).model_copy(update={"published_at": later, "obtained_at": later})
    negative = study.observation(plan, "migration", 2).model_copy(update={"obtained_at": later})
    register(actual, negative, study.observation(plan, "cost", 9))
    with store.connection() as db:
        assert lessons(db, rid, 1, FIRST + TICK) == []
        [before] = lessons(db, rid, 1, FIRST + 2 * TICK)
        [after] = lessons(db, rid, 1, later)
    assert before["status"] == "pending_eps" and before["mechanism"] == "unverified"
    assert [c["node_id"] for c in before["checks"] if c["observed"]] == ["cost"]
    assert after["status"] == "eps_hit_refuted" and after["mechanism"] == "refuted"
    assert next(c for c in after["checks"] if c["node_id"] == "migration")["status"] == "contradict"


def test_ambiguous_observation_times_cannot_establish_visibility(ledger):
    store, rid, plan, register = ledger
    key = register(hit(plan))
    with store.connection() as db:
        with pytest.raises(ValueError, match="時區"):
            lessons(db, rid, 1, FIRST.replace(tzinfo=None))
        [raw] = db.execute("SELECT payload FROM earnings_log WHERE action_key=?", (key + ":0",)).fetchone()
        for field, value in (("published_at", None), ("obtained_at", "2025-01-21T00:00:00")):
            data = json.loads(raw)
            data["event"]["actual"][field] = value
            db.execute("UPDATE earnings_log SET payload=? WHERE action_key=?", (json.dumps(data), key + ":0"))
            assert lessons(db, rid, 1, FIRST) == []


def test_observed_unknown_discounted_and_conflicting_checks_remain_distinct(ledger):
    store, rid, plan, register = ledger
    unknown = causal_model.Finding(
        node_id="price", source="資料", quote="未披露", note="缺明細", judgment="unknown", **study.SIM
    )
    partial = study.observation(plan, "migration", 1).model_copy(update={"credibility": 0.5})
    positive = study.observation(plan, "fit", 90)
    opposite = study.observation(plan, "fit", 60).model_copy(update={"source": "另一來源"})
    register(unknown, partial, positive, opposite)
    with store.connection() as db:
        [before] = lessons(db, rid, 1, FIRST + 2 * TICK)
        [after] = lessons(db, rid, 1, FIRST + 3 * TICK)
    assert before["recorded_at"] == (FIRST + 2 * TICK).isoformat()
    assert before["mechanism"] == "unverified"
    assert after["mechanism"] == "conflicting"
    checks = {c["node_id"]: c for c in after["checks"]}
    assert checks["fit"]["status"] == "conflicting"
    assert checks["price"]["observed"] and checks["price"]["status"] == "unknown"
    assert checks["price"]["evidence"][0]["judgment"] == "unknown"
    assert checks["migration"]["status"] == "unknown"
    assert checks["migration"]["evidence"] == [{"version": 2, "judgment": "contradict", "credibility": 0.5}]
    assert not checks["cost"]["observed"]


def test_later_rival_stays_separate_from_primary_mechanism(ledger):
    store, rid, plan, register = ledger
    main = [
        study.observation(plan, n.id, plan.assumptions[n.id].threshold)
        for n in plan.graph.nodes
        if n.role == "main"
    ]
    register(*main, hit(plan), study.observation(plan, "rival", 5))
    with store.connection() as db:
        [before] = lessons(db, rid, 1, FIRST + len(main) * TICK)
        [after] = lessons(db, rid, 1, FIRST + (len(main) + 1) * TICK)
    assert before["status"] == "eps_hit_supported"
    assert after["status"] == "eps_hit_competing"
    [rival] = [c for c in after["checks"] if c["role"] == "alternative"]
    assert rival["status"] == "support" and rival["falsifier"] and rival["check"]
