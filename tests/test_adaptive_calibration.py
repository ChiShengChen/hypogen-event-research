"""Use the production Unified register and settle path with a simulated clock."""

import json
from datetime import UTC, datetime, timedelta
from math import log

import pytest
from test_unified import EDGE, EVENT, Model, check, configuration

from research_app import unified_pool, unified_session, world_memory
from research_app.adapters import Fixture
from research_app.adaptive_calibration import summary
from research_app.enrichment import digest
from research_app.schema import Event
from research_app.store import Store

START = datetime(2024, 1, 1, tzinfo=UTC)


class Clock(datetime):
    current = START

    @classmethod
    def now(cls, tz=None):
        return cls.current.astimezone(tz)


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(unified_session, "datetime", Clock)
    monkeypatch.setattr(world_memory, "datetime", Clock)
    return Store(tmp_path / "clock.db")


def report(db, issuer="Current", day=100):
    Clock.current = START + timedelta(days=day)
    event = Event(
        event_text=EVENT,
        research_target=issuer,
        research_horizon="next",
        as_of=Clock.current,
    )
    return db.create(event, Fixture())["report_id"]


def history(
    db, issuer, day, *, source=None, replay=False, revise=False, values=(12,), delay=0
):
    rid = report(db, issuer, day)
    rev = db.save_child(rid, 1, db.revision(rid, 1)) if revise else 1
    pool = unified_session.generate(db, rid, rev, Model(), unified_pool.Generate())
    start = Clock.current
    deadline = start + timedelta(days=7)
    cfg = configuration(pool) | {
        "scope": issuer,
        "period": "next",
        "period_end": (start + timedelta(days=1)).date(),
        "purpose": "historical_replay" if replay else "live",
        "deadline": deadline,
        "edges": [EDGE],
    }
    session = unified_session.start(
        db, rid, rev, unified_session.Start.model_validate(cfg)
    )
    for i, value in enumerate(values):
        published = start + timedelta(days=2 + i)
        obtained = published if value is not None else deadline
        Clock.current = obtained + timedelta(hours=delay)
        body = check(
            i,
            scope=issuer,
            period="next",
            source=source or f"private {issuer}-{day}-{i}",
            obtained_at=obtained,
            published_at=published if value is not None else None,
            status="observed" if value is not None else "missing",
            quote=f"value {value}",
            value=value,
        )
        unified_session.observe(
            db, rid, rev, session["key"], unified_session.Check.model_validate(body)
        )
    return rid


def test_no_data_is_not_zero_error(db):
    current = report(db)
    result = summary(db, current, 1)
    assert result["status"] == "insufficient"
    assert result["n"] == result["availability_n"] == 0
    assert (
        result["brier"]
        is result["log_loss"]
        is result["ece"]
        is result["availability_brier"]
        is None
    )
    assert result["temporal"]["fitted"]["brier"] is None


def test_marginals_before_each_answer_and_separate_unknowns(db):
    history(db, "alpha", 1, values=(12, -12))
    history(db, "beta", 2, values=(None,))
    history(db, "gamma", 3, values=(0,))
    history(db, "delta", 4, delay=150)
    current = report(db)
    before = db.path.read_bytes()
    result = summary(db, current, 1)
    assert db.path.read_bytes() == before
    assert "private" not in json.dumps(result) and "alpha" not in str(result)
    assert result["n"] == 2 and result["issuers"] == 1
    # P(C2 | C1 support) = .725. Conditional on a decisive answer, reliability is .8.
    p = 0.725 * 0.8 + 0.275 * 0.2
    assert result["by_route"]["direct"]["brier"] == pytest.approx(p**2)
    assert result["brier"] == pytest.approx((0.25 + p**2) / 2)
    assert result["log_loss"] == pytest.approx(-(log(0.5) + log(1 - p)) / 2)
    assert result["ece"] == pytest.approx((0.5 + p) / 2)
    assert result["availability_n"] == 5
    assert result["availability_brier"] == pytest.approx((2 * 0.01 + 3 * 0.81) / 5)


def test_cutoff_replay_source_and_revision_isolation(db):
    history(db, "alpha", 1, source="Private A")
    history(db, "alpha", 1, revise=True, source="B")
    history(db, "beta", 2, source="  PRIVATE   A ")
    history(db, "Ｃurrent", 3)
    history(db, "replay", 4, replay=True)
    history(db, "exact", 8)
    history(db, "late", 7, delay=30)
    history(db, "future", 9)
    result = summary(db, report(db, day=10), 1)
    assert result["duplicates"] == 2
    assert result["availability_n"] == result["n"] == 1
    assert summary(db, report(db, "unknown"), 1)["n"] == 0


def test_walk_forward_uses_only_settled_other_issuers_and_equal_cluster_weight(db):
    # Two successes count as one issuer. A same-time settlement is not available yet.
    for name, day in (("a", 1), ("a", 2), ("b", 3), ("c", 5), ("x", 7)):
        history(db, name, day)
    history(db, "x", 11, values=(-12,))
    result = summary(db, report(db), 1)
    assert result["status"] == "evaluated"
    held = result["temporal"]
    assert held["n"] == held["issuers"] == result["availability_temporal"]["n"] == 1
    assert held["raw"]["brier"] == pytest.approx(0.25)
    fitted = (5 * 0.5 + 3) / 8
    assert held["fitted"]["brier"] == pytest.approx(fitted**2)
    assert held["fitted"]["log_loss"] == pytest.approx(-log(1 - fitted))
    assert held["fitted"]["ece"] == pytest.approx(fitted)
    assert result["by_route"]["switch"]["temporal"] == held


def test_incomplete_or_out_of_time_history_cannot_supply_a_label(db):
    history(db, "valid", 1)
    missing = history(db, "orphan", 2)
    invalid = history(db, "bad date", 3)
    future = history(db, "future", 101)
    # The second disclosure is already public when the second check becomes eligible.
    history(db, "old follow-up", 6, values=(12, -12), delay=25)
    with db.connection() as conn:
        conn.execute(
            "DELETE FROM earnings_log WHERE report_id=? AND kind='ue_pool'", (missing,)
        )
        conn.execute(
            "UPDATE earnings_log SET recorded_at=? WHERE report_id=? AND kind='ue_step'",
            (START.isoformat(), invalid),
        )
        conn.execute(
            "UPDATE earnings_log SET payload='invalid' WHERE report_id=? AND kind='ue_step'",
            (future,),
        )
    result = summary(db, report(db), 1)
    assert result["n"] == result["availability_n"] == 2
    assert set(result["by_route"]) == {"switch"}


@pytest.mark.parametrize("tamper", ["wrong_choice", "over_budget", "after_deadline"])
def test_replay_requires_the_registered_policy_to_request_each_check(db, tamper):
    rid = history(db, "edited", 1, values=(12, 12))
    current = report(db)
    assert summary(db, current, 1)["n"] == 2
    with db.connection() as conn:
        rows = conn.execute(
            "SELECT rowid, payload FROM earnings_log WHERE report_id=? AND kind IN ('ue_plan','ue_step') ORDER BY rowid",
            (rid,),
        ).fetchall()
        (plan_id, cfg), (one, first), (two, second) = [
            (k, json.loads(raw)) for k, raw in rows
        ]
        if tamper == "wrong_choice":
            # A genuine answer to another registered question, under step zero's valid key.
            second["version"] = 0
            conn.execute(
                "UPDATE earnings_log SET payload=? WHERE rowid=?",
                (json.dumps(second), one),
            )
        elif tamper == "over_budget":
            # Re-key everything so only the replayed budget distinguishes this history.
            cfg["budget"] = 0.04
            key = digest(["ue_plan", rid, 1, cfg])
            conn.execute(
                "UPDATE earnings_log SET action_key=?, payload=? WHERE rowid=?",
                (key, json.dumps(cfg), plan_id),
            )
            for rowid, item in ((one, first), (two, second)):
                item["session_key"] = key
                conn.execute(
                    "UPDATE earnings_log SET action_key=?, payload=? WHERE rowid=?",
                    (digest([key, item["version"]]), json.dumps(item), rowid),
                )
        else:
            # A settlement right at expiry is valid, but no further check can be opened.
            conn.execute(
                "UPDATE earnings_log SET recorded_at=? WHERE rowid=?",
                (cfg["deadline"], one),
            )
            later = (
                datetime.fromisoformat(cfg["deadline"]) + timedelta(hours=1)
            ).isoformat()
            second["observation"].update(published_at=later, obtained_at=later)
            second.update(outcome="unknown", decision="inconclusive", label="逾期")
            conn.execute(
                "UPDATE earnings_log SET recorded_at=?, payload=? WHERE rowid=?",
                (later, json.dumps(second), two),
            )
    result = summary(db, current, 1)
    assert (
        result["availability_n"]
        == result["n"]
        == (0 if tamper == "wrong_choice" else 1)
    )
