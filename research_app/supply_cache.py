"""Short-lived, point-in-time cache for V20 public search results."""

from datetime import datetime, timedelta, timezone
import json
from uuid import uuid4

from .adapters import AdapterError
from .schema import Document

POSITIVE_TTL = timedelta(hours=6)
NEGATIVE_TTL = timedelta(minutes=30)
LEASE = timedelta(minutes=12)  # three search rounds of up to 120 seconds each, with room to spare


def _now():
    return datetime.now(timezone.utc)


def _utc(value):
    if value.utcoffset() is None:
        raise ValueError("A timezone-aware timestamp is required")
    return value.astimezone(timezone.utc)


def _eligible(doc, limit):
    return (
        doc.kind == "disclosure"
        and not doc.synthetic
        and doc.availability_basis in ("search_observed", "search_undated")
        and max(doc.obtained_at, doc.published_at) <= limit
    )


def _skip(status, calls=0):
    return [], {"status": status, "calls": calls, "detail": {}}


def fetch(store, key, cutoff, loader, *, live_now=False, clock=_now):
    """Cache only a public lookup scoped by the caller's query, domains and model.

    The cache entry itself, even an empty result, must predate the cutoff.
    A short lease coalesces misses without holding a database lock over the network.
    """
    cutoff = _utc(cutoff)
    token = uuid4().hex
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE IF NOT EXISTS supply_cache_v20 (
                lookup_key TEXT PRIMARY KEY, expires_at TEXT NOT NULL,
                lease TEXT, cached_at TEXT, payload TEXT
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS supply_expiry_v20 ON supply_cache_v20(expires_at)")
        now = _utc(clock())
        limit = now if live_now else min(now, cutoff)
        db.execute("DELETE FROM supply_cache_v20 WHERE expires_at <= ?", (now.isoformat(),))
        row = db.execute(
            "SELECT expires_at, lease, cached_at, payload FROM supply_cache_v20 WHERE lookup_key=?",
            (key,),
        ).fetchone()
        if row and not row[1] and datetime.fromisoformat(row[2]) <= limit:
            body = json.loads(row[3])
            docs = [Document.model_validate(item) for item in body["docs"]]
            if not all(_eligible(doc, limit) for doc in docs):
                return _skip("failed")
            return docs, dict(
                status="hit" if docs else "negative_hit",
                calls=0,
                cached_at=row[2],
                expires_at=row[0],
                detail=body["detail"],
            )
        if limit < now or (row and not row[1]):
            return _skip("past_cutoff")
        if row:
            return _skip("in_flight")
        db.execute(
            "INSERT INTO supply_cache_v20 (lookup_key, expires_at, lease) VALUES (?, ?, ?)",
            (key, (now + LEASE).isoformat(), token),
        )

    payload = None
    try:
        loaded, detail = loader()
        finished = _utc(clock())
        if not live_now and finished > cutoff:
            return _skip("past_cutoff", 1)
        docs = [doc for doc in loaded if _eligible(doc, finished)]
        if len(docs) != len(loaded):
            # Unfiltered audit details could themselves mention excluded material.
            detail = {}
        # An incomplete collection is retried soon, like an empty one.
        expiry = finished + (POSITIVE_TTL if docs and not detail.get("partial") else NEGATIVE_TTL)
        body = {"docs": [doc.model_dump(mode="json") for doc in docs], "detail": detail}
        payload = json.dumps(body, ensure_ascii=False, allow_nan=False)
    except AdapterError:
        return _skip("failed", 1)
    finally:
        # A previous worker whose lease expired must never overwrite its successor.
        if payload is None:
            with store.connection() as db:
                db.execute("DELETE FROM supply_cache_v20 WHERE lookup_key=? AND lease=?", (key, token))

    with store.connection() as db:
        db.execute(
            """UPDATE supply_cache_v20 SET expires_at=?, lease=NULL, cached_at=?, payload=?
               WHERE lookup_key=? AND lease=?""",
            (expiry.isoformat(), finished.isoformat(), payload, key, token),
        )
    return docs, dict(
        status="searched" if docs else "empty",
        calls=1,
        cached_at=finished.isoformat(),
        expires_at=expiry.isoformat(),
        detail=detail,
    )
