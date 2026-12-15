"""V22 joins, evidence budget, replay isolation, public lookup and immutable settlement."""

import asyncio
import json
from copy import deepcopy
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.industry.forecast.v22 import study
from research.industry.selection.panels import RAW, read, replay, request
from research_app import active_forecast as v
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.sec_quarters import Snapshot
from research_app.store import Store

CASES = study.read("inputs.json")["cases"]
OUTCOMES = study.read("outcomes.json")
AS_OF = datetime.fromisoformat(study.read("locked.json")["cases"]["AMD"]["forecast"]["as_of"])


def snapshot(ticker="AMD", actual=False):
    raw = deepcopy(CASES[ticker])
    if actual:
        raw["quarters"].append(OUTCOMES[ticker])
    return raw


def run(**options):
    return v.predict(v.Request(snapshot=options.pop("snapshot", snapshot()), **options), AS_OF)


def test_all_locks_and_separate_outcomes():
    locks = study.lock()
    assert locks == study.read("locked.json")
    result = study.score(locks, OUTCOMES)
    assert result == study.read("results.json")
    assert result["n"] == 20
    assert sum(c["queries"] for c in result["cases"].values()) == 13


def test_independent_of_future_and_unobserved_metric():
    frozen = run()
    assert run(snapshot=snapshot(actual=True)) == frozen
    assert frozen["selected"] == "gross_margin" and set(frozen["observed"]) == {"gross_margin"}
    raw = snapshot()
    raw["quarters"][-1]["operating_income"] = "-1000000"
    assert run(snapshot=raw) == frozen
    raw["quarters"][-1]["gross"] = "1"
    changed = run(snapshot=raw)
    assert frozen["rows"] != changed["rows"] and frozen["ranking"] == changed["ranking"]
    assert all(x["outcome"] < frozen["sources"]["event"]["period_end"] for x in frozen["history"])


@pytest.mark.parametrize("options", [{"budget": 0}, {"cost_eps": "0.02425769"}, {"cost_eps": "100"}])
def test_stop_preserves_same_period_without_assigning_zero_to_unknown(options):
    result = run(**options)
    assert result["queries"] == 0 and result["stop"] and not result["observed"]
    assert result["rows"]["eps"]["delta"] == "0"


def test_not_enough_data_and_invalid_shift():
    raw = snapshot()
    raw["quarters"] = raw["quarters"][-4:]
    assert run(snapshot=raw)["ranking"] == []
    raw["quarters"] = raw["quarters"][-1:]
    with pytest.raises(EarningsError):
        run(snapshot=raw)
    with pytest.raises(EarningsError):
        run(period_end="2025-12-31")
    with pytest.raises(EarningsError):
        run(purpose="live")
    with pytest.raises(ValidationError):
        run(budget=2)
    with pytest.raises(ValidationError):
        run(cost_eps="-1")


def test_unmatched_or_invalid_actual_cannot_settle():
    f = run()
    with pytest.raises(EarningsError):
        v.resolve(f, Snapshot.model_validate(snapshot()))
    with pytest.raises(EarningsError):
        v.resolve(f, Snapshot.model_validate(snapshot("AAPL", True)))
    actual = Snapshot.model_validate(snapshot(actual=True))
    with pytest.raises(EarningsError):
        v.resolve(f | {"purpose": "live"}, actual, registered_at=actual.quarters[-1].published)
    with pytest.raises(EarningsError):
        v.resolve(f | {"period_end": "2025-06-30"}, actual)
    assert v.resolve(f, actual)["residuals"]["eps"]["actual"] == "0.54"


def test_snapshot_rejects_duplicate_or_impossible_rows():
    raw = snapshot()
    raw["quarters"].append(raw["quarters"][0])
    with pytest.raises(ValidationError):
        Snapshot.model_validate(raw)
    raw = snapshot()
    raw["quarters"][0]["eps"] = "123456789"
    with pytest.raises(ValidationError):
        Snapshot.model_validate(raw)


def create(db):
    event = Event(event_text="AMD 新產品毛利率變化", research_target="AMD", as_of=AS_OF)
    saved = db.create(event, Fixture())
    return saved["report_id"]


def test_ledger_joins_do_not_mutate_source(tmp_path):
    db = Store(tmp_path / "case.sqlite3")
    rid = create(db)
    path = f"/reports/{rid}/revisions/1/forecast-translation/active"
    before = db.revision(rid, 1)
    with TestClient(create_app(db, Fixture())) as api:
        assert api.get(path).json()["records"] == []
        assert api.post(path + "/preview", json={"snapshot": snapshot("META")}).status_code == 422
        assert (
            api.post(path + "/preview", json={"snapshot": snapshot(), "card_id": "absent"}).status_code
            == 422
        )
        payload = {"snapshot": snapshot(), "card_id": "F1"}
        result = api.post(path + "/preview", json=payload).json()
        assert result["original"]["id"] == "F1" and result["eps_gap"] is None
        assert api.get(path).json()["records"] == []
        frozen = api.post(path + "/register", json=payload).json()
        assert api.post(path + "/register", json=payload).json() == frozen
        assert frozen["id"] == result["fingerprint"]
        settle = path + "/" + frozen["id"] + "/resolve"
        assert api.post(settle, json=snapshot()).status_code == 422
        actual = api.post(settle, json=snapshot(actual=True)).json()
        assert actual["residuals"]["eps"]["improvement"] == "0.09724696"
        assert api.post(settle, json=snapshot(actual=True)).json() == actual
        from io import BytesIO

        from openpyxl import load_workbook

        assert api.post(settle, json=snapshot("META", True)).status_code == 422
        book = load_workbook(BytesIO(api.get(path.removesuffix("/active") + ".xlsx").content))
        assert book["V22 查證"]["A2"].value == "AMD"
        assert any(r[6].value == "稀釋 EPS" and r[9].value == 0.54 for r in book["V22 查證"].iter_rows())
        ledger = api.get(path).json()["records"]
        assert len(ledger) == 1 and ledger[0]["actual"] == actual
    assert db.revision(rid, 1) == before


def test_mcp_plan_and_preview(tmp_path):
    db = Store(tmp_path / "mcp.sqlite3")
    rid = create(db)
    server = create_server(db, Fixture())

    async def ask(**options):
        _, result = await server.call_tool("forecast_active", dict(report_id=rid, revision=1, **options))
        return result

    assert asyncio.run(ask())["version"] == 22
    assert asyncio.run(ask(inputs={"snapshot": snapshot()}))["queries"] == 1


def test_automatic_feed_is_optional_bound_and_time_safe(tmp_path, monkeypatch):
    db = Store(tmp_path / "cache.sqlite3")
    monkeypatch.delenv("RESEARCH_V22_SEC_DIR", raising=False)
    old = create(db)
    assert "v22" not in db.revision(old, 1)
    monkeypatch.setenv("RESEARCH_V22_SEC_DIR", str(tmp_path))
    file = tmp_path / "AMD.json"
    data = snapshot()
    file.write_text(json.dumps(data))
    future = create(db)
    assert "rows" not in db.revision(future, 1)["v22"]
    data["captured_at"] = AS_OF.isoformat()
    file.write_text(json.dumps(data))
    current = create(db)
    report = db.revision(current, 1)
    assert create(db) == current and len({old, future, current}) == 3
    assert "V22 財報查證" in report["markdown"] and report["v22"]["selected"] == "gross_margin"
    assert report["hypotheses"] == db.revision(old, 1)["hypotheses"]
    file.write_text("{")
    assert "stop" in v.configured("AMD", AS_OF)
    assert v.configured("../AMD", AS_OF) is None


def test_eps_consensus_requires_exact_target_period():
    key = dict(
        issuer="AMD",
        basis="US_GAAP",
        duration="quarter",
        currency="USD",
        scope="consolidated",
        period_end=OUTCOMES["AMD"]["end"],
    )
    ref = dict(low=".25", high=".25", mid=".25", provider="test")
    b = dict(key=key, references={"consensus": {"eps": ref}})
    report = dict(as_of=AS_OF.isoformat(), target="AMD", forecast_translation={"baselines": [b]})
    assert not v.preview(report, v.Request(snapshot=snapshot()))["eps_gap"]
    spec = v.Request(snapshot=snapshot(), period_end=key["period_end"])
    assert v.preview(report, spec)["eps_gap"]["vs_mid"] == "0.00912845"
    key["currency"] = "TWD"
    assert not v.preview(report, spec)["eps_gap"]


def test_v20_free_questions_do_not_change():
    original = read(RAW / "a3.json")
    for key in ("S1", "S2", "S3", "S4"):
        report = replay(request(2), key, original[key], True)
        copy = deepcopy(report)
        result = v.plan(report)
        assert result["checks"] and report == copy
        assert all(row["variable"] and row["original"] and row["inputs"] for row in result["checks"])


def test_stress_selection_uses_loss_not_interval_width():
    def check(name, lo, hi):
        return dict(
            driver=name,
            eps_min=str(lo),
            eps_max=str(hi),
            question=name,
            public_check="disclosure",
            falsifier="outside",
            status="crosses",
        )

    group = dict(target_eps="5", checks=[check("revenue", 4, 100), check("opex", 3, 7)])
    b = dict(key={"currency": "USD"}, reverse_checks=[group])
    result = v.priority({"baselines": [b]})[0]["candidates"]
    assert [(i["driver"], i["stress_value_eps"]) for i in result] == [("opex", "1"), ("revenue", "0.5")]


def test_public_search_is_bounded_cached_and_detached(tmp_path, monkeypatch):
    db = Store(tmp_path / "search.sqlite3")
    rid = create(db)
    initial = db.revision(rid, 1)

    class Search(Fixture):
        def search(self, schema, instruction, context):
            assert "operating_question" in context
            assert "consensus" not in json.dumps(context)
            return schema(
                sources=[
                    dict(url="https://sec.gov/public", published_on="2025-01-01", summary="分部營收待核")
                ],
                gaps=[],
            ), [{"results": [{"url": "https://sec.gov/public"}]}]

    def lookup(budget=1):
        return v.lookup(db, rid, 1, v.Lookup(budget=budget), Search())

    assert lookup()["status"] == "disabled"
    event = db.event(rid).model_copy(update={"search_mode": "live", "search_domains": ["sec.gov"]})
    monkeypatch.setattr(db, "event", lambda _: event)
    assert lookup(0)["calls"] == 0
    first = lookup()
    assert first["calls"] == 1 and first["sources"][0]["source"] == "https://sec.gov/public"
    assert lookup()["status"] == "hit"
    assert db.revision(rid, 1) == initial


def test_later_time_transfer_reproduces_locked_numbers(monkeypatch):
    monkeypatch.setattr(study, "HERE", study.HERE / "later")
    locked = study.lock()
    assert locked == study.read("locked.json")
    results = study.score(locked, study.read("outcomes.json"))
    assert results == study.read("results.json") and study.matched(results) == study.read("matched.json")
    meta = locked["cases"]["META"]["forecast"]
    assert v.countercheck(meta)["metric"] == "opex"
    s = Snapshot.model_validate(
        study.read("inputs.json")["cases"]["META"] | {"quarters": [study.read("outcomes.json")["META"]]}
    )
    actual = v.resolve(meta, s)
    assert actual["driver_direction"] == "same"
    assert actual["operating_bridge"] == {
        "gross_profit": "10446000000",
        "opex": "12112000000",
        "operating_income": "-1666000000",
    }


@pytest.mark.parametrize(
    "question, variable",
    [
        ("客戶從年付換月付，扣掉前方案收入後還剩多少？", "每戶淨增收入"),
        ("通路庫存下降是否來自零售量上升？", "通路庫存變動"),
        ("現金資本支出會吃掉自由現金流嗎？", "自由現金流變動"),
        ("平均售價是產品組合造成的嗎？", "同類淨價與組合"),
        ("是否只是基期重列？", "可比基期"),
    ],
)
def test_disclosure_priority_does_not_relabel_the_underlying_question(question, variable):
    card = dict(
        id="F1",
        question=question,
        status="needs_inputs",
        driver="other",
        supplement={"bridge": "原增量損益", "discriminator": "原訊號"},
    )
    result = v.gaps(card)
    assert result["variable"] == variable and result["original"] == question
    assert result["bridge"] == "原增量損益" and result["discriminator"] == "原訊號"
