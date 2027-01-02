"""Offline cache tests use independent SQLite connections and a deterministic clock."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Event

import pytest

from research_app.adapters import AdapterError
from research_app.schema import Document
from research_app.store import Store
from research_app.supply_cache import fetch

START = datetime(2026, 1, 1, 12, tzinfo=timezone(timedelta(hours=8)))


def disclosure(name="one", when=START, **changes):
    fields = dict(
        id=name,
        kind="disclosure",
        source=f"https://ir.example/{name}",
        published_at=START - timedelta(days=1),
        obtained_at=when,
        availability_basis="search_observed",
        paragraphs={"summary": name},
    )
    return Document.model_validate(fields | changes)


def never():
    pytest.fail("unexpected search")


@pytest.fixture
def db(tmp_path):
    return Store(tmp_path / "db")


@pytest.mark.parametrize("found, ttl_seconds", [(True, 21600), (False, 1800)])
def test_ttl_scope_and_earlier_cutoff(db, found, ttl_seconds):
    docs = [disclosure()] if found else []
    now = START

    def get(cutoff, load=never, key="a"):
        return fetch(db, key, cutoff, load, clock=lambda: now)

    loaded, audit = get(START, lambda: (docs, {"note": "first"}))
    assert audit["status"] == ("searched" if found else "empty") and audit["calls"] == 1
    assert loaded == docs
    now += timedelta(seconds=ttl_seconds - 1)
    assert get(START - timedelta(microseconds=1)) == (
        [],
        dict(status="past_cutoff", calls=0, detail={}),
    )
    assert get(START, key="different")[1]["status"] == "past_cutoff"
    saved, audit = get(START)
    assert saved == docs and audit["calls"] == 0 and audit["detail"] == {"note": "first"}
    assert audit["status"] == ("hit" if found else "negative_hit")
    assert datetime.fromisoformat(audit["expires_at"]) == START + timedelta(seconds=ttl_seconds)
    now += timedelta(seconds=1)
    assert get(START)[1]["status"] == "past_cutoff"
    assert get(now, lambda: ([], {}))[1]["calls"] == 1


def test_filter_unsafe_sources_and_preserve_observed_time(db):
    now = START + timedelta(minutes=10)
    items = [
        disclosure("kept"),
        disclosure("future", when=now + timedelta(seconds=1)),
        disclosure("sim", synthetic=True),
        disclosure("scenario", kind="scenario"),
        disclosure("recorded", availability_basis="recorded"),
        disclosure("replay", availability_basis="replay_day_end"),
    ]
    docs, audit = fetch(db, "x", now, lambda: (items, {"secret": "future"}), clock=lambda: now)
    assert docs == [items[0]] and audit["detail"] == {}
    cached, again = fetch(Store(db.path), "x", now, never, clock=lambda: now)
    assert cached == docs and cached[0].obtained_at == START and again["detail"] == {}
    assert fetch(db, "x", START, never, clock=lambda: now)[1]["status"] == "past_cutoff"


def test_request_deadline_and_live_collection(db):
    now = START

    def slow():
        nonlocal now
        now += timedelta(minutes=1)
        return [disclosure(when=now)], {"note": "later"}

    assert fetch(db, "x", START, slow, clock=lambda: now) == (
        [],
        dict(status="past_cutoff", calls=1, detail={}),
    )
    docs, audit = fetch(db, "x", START, slow, clock=lambda: now, live_now=True)
    assert len(docs) == 1 and docs[0].obtained_at == now and audit["status"] == "searched"
    with pytest.raises(ValueError):
        fetch(db, "x", now.replace(tzinfo=None), never, clock=lambda: now)


def test_failed_loader_does_not_poison_a_retry(db):
    def failed():
        raise AdapterError("private upstream failure")

    def get(loader):
        return fetch(db, "x", START, loader, clock=lambda: START)

    assert get(failed) == ([], dict(status="failed", calls=1, detail={}))
    assert get(lambda: ([disclosure()], {}))[1]["status"] == "searched"


def test_concurrent_lease_and_stale_worker(db):
    started, release = Event(), Event()
    now = START

    def get(key, loader):
        return fetch(db, key, START, loader, clock=lambda: now, live_now=True)

    def slow():
        started.set()
        assert release.wait(5)
        return [disclosure("stale")], {}

    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(get, "x", slow)
        try:
            assert started.wait(5)
            assert get("x", never)[1]["status"] == "in_flight"
            assert get("y", lambda: ([], {}))[1]["status"] == "empty"
            now += timedelta(minutes=13)
            assert get("x", lambda: ([disclosure("new", now)], {}))[1]["status"] == "searched"
        finally:
            release.set()
        first.result()
    assert get("x", never)[0][0].id == "new"
