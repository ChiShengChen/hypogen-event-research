"""P3 end to end, including immutable one-observation settlement."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.hypogen2.memory_replay import follow, publish
from research_app import contrast as c
from research_app import contrast_session as session
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.mcp_server import create_server
from research_app.store import Store

START = "2025-01-01T00:00:00Z"
END = "2025-05-01T00:00:00Z"
PUBLISHED = "2025-04-02T10:00:00Z"
LATER = "2025-04-02T12:00:00Z"


@pytest.fixture
def state(tmp_path):
    db = Store(tmp_path / "db")
    event = follow("星澄科技", date=START, text="折讓後售價是否下降？", mode="off")
    report = publish(db, event.model_copy(update={"research_horizon": "2025Q1"}))
    rid = report["report_id"]
    path = f"/reports/{rid}/revisions/1/forecast-translation/contrast"
    draft = session.view(db, rid, 1)["drafts"][0]
    assert draft["method"] == "local" and not draft["calls"]
    p = dict(draft["plan"], deadline=END, direct=True, confirmed=True)
    return db, rid, path, p


def finding(p, **updates):
    return {
        **{k: p[k] for k in ("scope", "period", "unit", "metric")},
        "status": "observed",
        "source": "同口徑附表",
        "quote": "按附表計算為 ($12.00)。",
        "value": "-12",
        "published_at": PUBLISHED,
        "obtained_at": LATER,
        **updates,
    }


def missing(p, **updates):
    return (
        finding(
            p,
            status="missing",
            value=None,
            quote="已查明細，沒有揭露",
            published_at=None,
            obtained_at=END,
        )
        | updates
    )


@pytest.mark.parametrize(
    ("quote", "number"),
    [
        ("−5.0，其他", -5),
        ("−$5,000.", -5000),
        ("USD (12%)", -12),
        ("($12)", -12),
        ("負 12", -12),
        ("-€12", -12),
        ("$12.", 12),
        ("+12, while …", 12),
        ("-NT$ 120", -120),
        ("（３，２００）", -3200),
    ],
)
def test_signed_quotes(quote, number):
    assert c.quoted(quote, Decimal(number))
    assert not c.quoted(quote, Decimal(-number))


@pytest.mark.parametrize(
    ("quote", "number"),
    [
        ("12e3", 12),
        ("12e-3", -3),
        ("12E+3", 3),
        ("12,34", 34),
        ("12.345", 12),
        ("1234", 34),
        ("-12.2", 2),
        ("1,234", 234),
        (".12", 12),
    ],
)
def test_no_numeric_substrings(quote, number):
    assert not c.quoted(quote, Decimal(number))


def test_two_thresholds(state):
    p = c.Plan(
        **(state[-1] | {"lower_cut": "-2", "upper_cut": "3", "basis": "容許誤差"})
    )
    for value in [-2, 0, 3]:
        assert c.classify(p, Decimal(value)) == "inconclusive"
    assert c.classify(p, Decimal(5), Decimal(2)) == "inconclusive"
    assert c.classify(p, Decimal(-4), Decimal(2)) == "inconclusive"
    assert c.classify(p, Decimal("-4.01"), Decimal(2)) == "lower"
    assert c.classify(p, Decimal("5.01"), Decimal(2)) == "upper"


def test_review_before_registering(state):
    db, rid, path, p = state
    with TestClient(create_app(db, Fixture())) as api:
        assert api.get(path).json()["records"] == []
        assert api.post(path + "/preview", json=p).json()["availability"] is None
        for change in [
            {"direct": False},
            {"confirmed": False},
            {"upper_mechanism": " "},
            {"lower_mechanism": p["upper_mechanism"] + "！"},
            {"upper_reason": p["lower_reason"]},
            {"confounder": p["assumption"]},
            {"attempted": 1},
            {"obtained": 1},
            {"deadline": START},
            {"upper_cut": "1"},
            {"lower_cut": "2", "basis": "同口徑"},
            {"scope": "事件標的"},
            {"period": "原題指定期間"},
        ]:
            preview = api.post(path + "/preview", json=p | change).json()
            assert preview["gaps"] and not preview["ready"]
            assert api.post(path + "/register", json=p | change).status_code == 422
        for change in [
            {"attempted": True},
            {"confirmed": "yes"},
            {"deadline": "2025-01-12T00:00:00"},
            {"original_sha256": "0" * 64},
        ]:
            assert api.post(path + "/register", json=p | change).status_code == 422
        assert not session.view(db, rid, 1)["records"]


def test_rest_one_check_and_canonical_retries(state):
    db, rid, path, p = state
    p.update(attempted=3, obtained=2, history_source="先前三份同口徑報表")
    with TestClient(create_app(db, Fixture())) as api:
        entry = api.post(path + "/register", json=p).json()
        assert entry["availability"] == 0.6
        key = entry["key"]
        alt = p | {
            "lower_cut": "-0.00",
            "upper_cut": "0.00",
            "deadline": "2025-05-01T08:00:00+08:00",
        }
        assert api.post(path + "/register", json=alt).json() == entry
        url = path + "/" + key + "/resolve"
        for change in [
            {"value": "12"},
            {"published_at": None},
            {"published_at": START},
            {"published_at": END},
            {"error": "-1"},
            {"obtained_at": "2999-01-01T00:00:00Z"},
            *[{field: "錯置口徑"} for field in ("scope", "period", "metric", "unit")],
        ]:
            assert api.post(url, json=finding(p, **change)).status_code == 422
        assert api.post(url, json=missing(p, obtained_at=LATER)).status_code == 422
        assert api.post(url, json=missing(p, value=0)).status_code == 422
        assert api.post(url, json=missing(p, error=1)).status_code == 422
        closed = api.post(url, json=finding(p)).json()
        assert closed["result"]["decision"] == "lower"
        assert p["upper_mechanism"] in closed["result"]["explanation"]
        retry = finding(p, value="-12.00", published_at="2025-04-02T18:00:00+08:00")
        assert api.post(url, json=retry).json() == closed
        assert api.post(url, json=missing(p)).status_code == 422
        assert api.get(path).json()["records"] == [closed]
    assert session.view(Store(db.path), rid, 1)["records"] == [closed]


def test_deadline_without_fictitious_publication_and_with_late_value(state):
    db, rid, _path, p = state
    key = session.register(db, rid, 1, c.Plan(**p))["key"]
    result = session.resolve(db, rid, 1, key, c.Observation(**missing(p)))["result"]
    assert (
        result["decision"] == "missing"
        and result["observation"]["published_at"] is None
    )
    with pytest.raises(EarningsError):
        session.resolve(db, rid, 1, key, c.Observation(**finding(p)))
    with pytest.raises(ValidationError):
        c.Observation(**missing(p, published_at="2025-05-03T00:00:00Z"))
    q = c.Plan(**(p | {"deadline": "2025-04-01T00:00:00Z"}))
    key = session.register(db, rid, 1, q)["key"]
    late = session.resolve(db, rid, 1, key, c.Observation(**finding(p)))
    assert late["result"]["decision"] == "inconclusive"


def test_live_registration_clock_and_period(state, monkeypatch):
    db, rid, _path, p = state
    p.update(purpose="live", period_end="2025-03-31")

    class Clock(datetime):
        at = datetime(2025, 1, 12, tzinfo=UTC)

        @classmethod
        def now(cls, tz):
            return cls.at

    monkeypatch.setattr(session, "datetime", Clock)
    for change in [
        {"period_end": None},
        {"period_end": "2025-01-11"},
        {"period_end": "2025-06-01"},
    ]:
        with pytest.raises(EarningsError):
            session.register(db, rid, 1, c.Plan(**(p | change)))
    plan = c.Plan(**p)
    key = session.register(db, rid, 1, plan)["key"]
    with pytest.raises(EarningsError):
        session.resolve(db, rid, 1, key, c.Observation(**finding(p)))
    Clock.at = datetime(2025, 4, 3, tzinfo=UTC)
    with pytest.raises(EarningsError):
        session.resolve(
            db,
            rid,
            1,
            key,
            c.Observation(**finding(p, published_at="2025-01-10T00:00:00Z")),
        )
    with pytest.raises(EarningsError, match="期中資料"):
        session.resolve(
            db,
            rid,
            1,
            key,
            c.Observation(**finding(p, published_at="2025-03-01T00:00:00Z")),
        )
    Clock.at = datetime(2025, 5, 2, tzinfo=UTC)
    result = session.resolve(db, rid, 1, key, c.Observation(**finding(p)))["result"]
    assert result["decision"] == "inconclusive"
    assert session.register(db, rid, 1, plan)["key"] == key


def test_conflicting_writers(state):
    db, rid, _path, p = state
    key = session.register(db, rid, 1, c.Plan(**p))["key"]

    def settle(value):
        obs = c.Observation(**finding(p, value=value, quote=f"計算結果為 {value}"))
        try:
            return session.resolve(db, rid, 1, key, obs)["result"]["decision"]
        except EarningsError:
            return "refused"

    with ThreadPoolExecutor(2) as pool:
        outcomes = list(pool.map(settle, [-1, 1]))
    assert outcomes.count("refused") == 1
    records = session.view(db, rid, 1)["records"]
    assert len(records) == 1 and records[0]["result"]["decision"] in outcomes


def test_generation_minimizes_context_and_rejects_bad_numbers(state):
    db, rid, _path, p = state
    report = db.revision(rid, 1)
    card = dict(
        report["forecast_translation"]["cards"][0],
        evidence_ids=["q", "later", "madeup"],
    )
    quote = {
        "id": "q",
        "quote": "可見公告",
        "kind": "disclosure",
        "published_at": START,
        "obtained_at": START,
    }
    report["evidence"] = [
        quote,
        dict(quote, id="later", obtained_at=LATER),
        dict(quote, id="madeup", synthetic=True),
        dict(quote, id="other"),
    ]

    class Adapter:
        calls = 0

        def _generate(self, schema, prompt, data):
            self.calls += 1
            assert data["quotes"] == [{"id": "q", "quote": "可見公告"}]
            assert "world_memory" not in data and "rows" not in data
            proposal = {k: p[k] for k in c.Pair.model_fields}
            if self.calls > 1:
                proposal["metric"] += " 998877 美元"
            return schema(proposal=proposal, gap="")

    adapter = Adapter()
    for origin in ("memory", "plan", "link", "unrecognized"):
        d = c.generate(report, card | {"origin": origin}, adapter)
        assert not d["model_allowed"] and d["calls"] == adapter.calls == 0
    assert c.generate(report, card, adapter)["method"] == "model"
    rejected = c.generate(report, card, adapter)
    assert rejected["method"] == "local" and rejected["fallback"] and adapter.calls == 2


def test_report_card_dependencies(state):
    db, rid, _path, p = state
    report = db.revision(rid, 1)
    card = report["forecast_translation"]["cards"][0]
    now = datetime(2025, 1, 2, tzinfo=UTC)
    for origin in ["plan", "memory"]:
        card.update(
            origin=origin, period_end="2025-01-01" if origin == "plan" else "2025-03-31"
        )
        report["world_memory"] = {"mode": "replay"}
        p.update(
            original_sha256=c.generate(report, card)["original_sha256"],
            purpose="live",
            period_end="2025-03-31",
        )
        assert not c.preview(report, c.Plan(**p), now=now)["ready"]


def test_mcp_and_rest_share_state(state):
    db, rid, path, p = state
    server = create_server(db, Fixture())

    async def check():
        async def call(name, **kwargs):
            _, result = await server.call_tool(
                "forecast_contrast" + name, {"report_id": rid, "revision": 1, **kwargs}
            )
            return result

        assert not (await call(""))["records"]
        assert (await call("", inputs=p))["ready"]
        assert (
            await call(
                "_generate",
                inputs={"card_id": p["card_id"]},
                request_id="generate-contrast-p3",
            )
        )["method"] == "local"
        saved = await call("_register", inputs=p, request_id="register-contrast-p3")
        kwargs = {
            "key": saved["key"],
            "inputs": finding(p, error=12),
            "request_id": "resolve-contrast-p3",
        }
        result = await call("_resolve", **kwargs)
        assert result == await call("_resolve", **kwargs)
        assert result["result"]["decision"] == "inconclusive"
        assert (await call(""))["records"] == [result]
        return result

    closed = asyncio.run(check())
    with TestClient(create_app(db, Fixture())) as api:
        assert api.get(path).json()["records"] == [closed]
