"""Quarter-by-quarter note updates, including availability and revision accounting."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from research_app import analyst_coverage as coverage
from research_app import mcp_server
from research_app.adapters import LinkedFixture
from research_app.api import create_app
from research_app.store import Store


def fixture(name):
    return json.loads(
        Path("research_app/examples", name + ".json").read_text(encoding="utf8")
    )


def create(c, focus="earnings", suffix=""):
    value = fixture("asml-earnings")
    value["event_text"] += suffix
    created = c.post("/events", json=value).json()
    base = f"/reports/{created['report_id']}/revisions/1/analyst-notes"
    item = c.post(base, json={"focus": focus}).json()
    return base + "/" + item["memo_id"] + "/coverage"


@pytest.fixture
def study(tmp_path):
    db = Store(tmp_path / "coverage.db")
    with TestClient(create_app(db, LinkedFixture())) as c:
        yield c, create(c), db


DEMO = "example"
REPLAY = "historical_replay"
START = "2024-10-15T23:59:59Z"
FIRST = "2025-01-29T23:59:59Z"
SECOND = "2025-04-16T23:59:59Z"


def read(c, path, as_of=None, mode=DEMO):
    result = c.get(path, params={"mode": mode, **({"as_of": as_of} if as_of else {})})
    assert result.status_code == 200, result.text
    return result.json()


def add(c, path, item, mode=REPLAY):
    return c.post(path + "/releases", json={"mode": mode, "release": item})


def checks():
    return {
        "mode": REPLAY,
        "signals": [
            {
                "angle": 1,
                "period_end": "2024-12-31",
                "metric": "revenue",
                "op": "gt",
                "threshold": "9000000000",
                "implication": "support",
            }
        ],
    }


def metric(row, key):
    return next(m for m in row["metrics"] if m["metric"] == key)


def test_three_strict_vintages_no_answer_leakage(study):
    c, path, _ = study
    note = path.removesuffix("/coverage")
    frozen = c.get(note).json()
    before = read(c, path, START)
    assert not before["sources"] and before["summary"] == {
        "paired": 0,
        "reported": 0,
        "updated": 0,
    }
    assert all(q["status"] == "pending" and not q["update"] for q in before["periods"])
    assert before["angles"][0]["checks"][0]["triggered"] is None
    first = read(c, path, FIRST)
    q4, next_q = first["periods"]
    assert q4["status"] == "reported" and next_q["status"] == "revised"
    assert next_q["update"]["available_at"] == first["cutoff"]
    assert next_q["received_at"] is None and next_q["attribution"] is None
    assert all(m["actual"] is None and "error" not in m for m in next_q["metrics"])
    assert "7742" not in json.dumps(first)
    assert first["angles"][0]["checks"][0]["triggered"]
    assert first["angles"][0]["decision"] == "needs_review"
    last = read(c, path, SECOND)
    assert last["summary"] == {"reported": 2, "updated": 1, "paired": 1}
    assert last["periods"][1]["update"] == next_q["update"]
    assert last["periods"][0] == q4
    assert read(c, path, FIRST) == first and c.get(note).json() == frozen
    assert len({x["snapshot_id"] for x in [before, first, last]}) == 3
    assert not read(c, path, mode="live")["sources"]
    assert not read(c, path, mode=REPLAY)["sources"]


def test_revisions_are_not_treated_as_original_skill(study):
    c, path, _ = study
    q4, q1 = read(c, path, SECOND)["periods"]
    assert metric(q4, "revenue")["position"] == "inside"
    r = metric(q1, "revenue")
    assert r["position"] == "above"
    assert (r["original"], r["revised"], r["actual"]) == (
        "6000000000",
        "7750000000",
        "7742000000",
    )
    assert r["updated_error"] == "-8000000" and r["error_reduction"] == "1734000000"
    assert Decimal(metric(q1, "gross_margin_pct")["updated_error"]) == Decimal("1.5")
    assert Decimal(metric(q1, "net_income")["updated_error"]) == 63486000
    assert metric(q1, "diluted_eps")["actual"] is None
    for q in (q4, q1):
        for label in ("attribution", "updated_attribution"):
            if q[label] is None:
                continue
            b = {k: Decimal(v) for k, v in q[label].items()}
            assert (
                b["sales_effect"] + b["margin_effect"] + b["reported_residual"]
                == b["gross_error"]
            )
            assert b["gross_error"] + b["other_effect"] == b["net_error"]
    assert Decimal(q4["attribution"]["reported_residual"]) == 1029000


@pytest.mark.parametrize(
    "change",
    [
        {"issuer": "ASML2"},
        {"scope": "division"},
        {"currency": "USD"},
        {"basis": "IFRS"},
        {"duration": "year"},
        {"scale": "billion"},
        {"period_end": "2023-12-31"},
        {"published_at": START},
        {"obtained_at": "2000-01-01T00:00:00Z"},
        {"obtained_at": "2099-01-01T00:00:00Z"},
        {"source_url": "javascript:alert(1)"},
        {"locator": " "},
        {"actual": {"revenue": "-5"}},
        {"actual": {"revenue": "100", "gross_margin_pct": "10", "gross_profit": "90"}},
        {
            "guidance": {
                "period_end": "2025-03-31",
                "revenue": ["17", "10"],
                "gross_margin_pct": ["50", "55"],
            }
        },
        {
            "guidance": {
                "period_end": "2024-12-31",
                "revenue": ["10", "12"],
                "gross_margin_pct": ["50", "55"],
            }
        },
    ],
)
def test_rejects_unusable_release_atomically(study, change):
    c, path, _ = study
    invalid = {**fixture("coverage/asml")[0], **change}
    assert add(c, path, invalid).status_code == 422
    assert not read(c, path, mode=REPLAY)["sources"]


def test_one_immutable_release_for_all_comparable_notes(study):
    c, path, _ = study
    other = create(c, suffix=" 另一份同公司研報")
    release = fixture("coverage/asml")[0]
    first = add(c, path, release).json()
    retry = add(c, other, release).json()
    assert first["receipt"]["created"] and not retry["receipt"]["created"]
    assert first["receipt"]["recorded_at"] == retry["receipt"]["recorded_at"]
    assert first["coverage"]["periods"] == read(c, other, mode=REPLAY)["periods"]
    assert add(c, other, {**release, "locator": "different table"}).status_code == 422
    assert add(c, other, release, "live").status_code == 422
    assert c.post(other + "/checks", json=checks()).status_code == 422
    assert c.get(create(c, focus="supply")).status_code == 422
    assert c.get(path.replace("/revisions/1/", "/revisions/2/")).status_code == 404


def test_cutoff_includes_receipt_and_ignores_late_guidance(study):
    c, path, _ = study
    first, last = fixture("coverage/asml")
    first["obtained_at"] = "2025-04-01T00:00:00Z"
    assert add(c, path, first).status_code == 200
    assert not read(c, path, FIRST, REPLAY)["sources"]
    assert add(c, path, last).status_code == 200
    assert read(c, path, SECOND, REPLAY)["summary"] == {
        "reported": 2,
        "updated": 0,
        "paired": 0,
    }
    for time in ("2024-09-01T00:00:00Z", "2025-01-01T00:00:00", "2099-01-01T00:00:00Z"):
        assert c.get(path, params={"mode": DEMO, "as_of": time}).status_code == 422


def test_live_uses_the_actual_import_clock(study, monkeypatch):
    c, path, db = study
    # Simulate a note that really existed before the filings.
    with db.connection() as conn:
        conn.execute(
            "UPDATE earnings_log SET recorded_at=? WHERE kind='analyst_note'", (START,)
        )
    first, last = fixture("coverage/asml")
    clock = ["2024-10-16T12:00:00Z"]
    monkeypatch.setattr(coverage, "now", lambda: datetime.fromisoformat(clock[0]))
    assert (
        c.post(path + "/checks", json={**checks(), "mode": "live"}).status_code == 200
    )
    assert add(c, path, first, "live").status_code == 422
    clock[0] = "2025-04-02T12:00:00Z"
    assert add(c, path, first, "live").status_code == 200
    assert not read(c, path, FIRST, "live")["sources"]
    assert not read(c, path, mode="live")["periods"][1]["update"]
    clock[0] = "2025-04-17T12:00:00Z"
    assert add(c, path, last, "live").status_code == 200
    assert read(c, path, mode="live")["summary"]["paired"] == 0
    assert (
        sum(q["status"] == "reported" for q in read(c, path, SECOND, "live")["periods"])
        == 1
    )
    assert not read(c, path, mode=REPLAY)["sources"]


def test_checks_are_frozen_and_missing_metrics_are_not_falsifiers(study):
    c, path, _ = study
    url = path + "/checks"
    body = checks()
    row = body["signals"][0]
    for invalid in (
        {"angle": 2},
        {"period_end": "2025-12-31"},
        {"op": "="},
        {"threshold": "nan"},
    ):
        assert (
            c.post(
                url, json={"mode": REPLAY, "signals": [{**row, **invalid}]}
            ).status_code
            == 422
        )
    assert c.post(url, json={"mode": REPLAY, "signals": [row, row]}).status_code == 422
    body["signals"] += [{**row, "metric": "diluted_eps"}, {**row, "op": "lt"}]
    assert c.post(url, json=body).json()["created"]
    assert not c.post(url, json=body).json()["created"]
    assert c.post(url, json=checks()).status_code == 422
    assert add(c, path, fixture("coverage/asml")[0]).status_code == 200
    angle = read(c, path, FIRST, REPLAY)["angles"][0]
    assert [s["triggered"] for s in angle["checks"] if s["origin"] == "registered"] == [
        True,
        None,
        False,
    ]
    assert not read(c, path, FIRST)["registered"]


def test_partial_unit_scaled_earnings_do_not_infer_missing_data(study):
    c, path, _ = study
    release = fixture("coverage/asml")[0]
    release.pop("guidance")
    release.update(
        scale="units", actual={"revenue": "9000000000", "diluted_eps": "2.32"}
    )
    q = add(c, path, release).json()["coverage"]["periods"][0]
    assert metric(q, "revenue")["error"] == "0"
    assert metric(q, "diluted_eps")["actual"] == "2.32" and not q["attribution"]


def test_competing_imports_do_not_duplicate_or_overwrite(study):
    c, path, _ = study
    release = fixture("coverage/asml")[0]
    with ThreadPoolExecutor(max_workers=3) as t:
        out = list(t.map(lambda _: add(c, path, release).json(), range(3)))
    assert sum(x["receipt"]["created"] for x in out) == 1


def test_html_exports_the_same_snapshot_and_escapes_locator(study):
    c, path, _ = study
    release = {**fixture("coverage/asml")[0], "locator": "<script>external()</script>"}
    assert add(c, path, release).status_code == 200
    view = read(c, path, FIRST, REPLAY)
    html = c.get(path + "/exports/html", params={"mode": REPLAY, "as_of": FIRST})
    assert (
        html.status_code == 200
        and "default-src 'none'" in html.headers["content-security-policy"]
    )
    assert "&lt;script&gt;" in html.text and "<script>" not in html.text
    assert view["snapshot_id"][:12] in html.text and "7,742" not in html.text
    assert (
        "基本 EPS" in html.text and 'href="#R1"' in html.text and 'id="R1"' in html.text
    )


def test_mcp_uses_the_same_ledger(study, tmp_path, monkeypatch):
    c, path, db = study
    monkeypatch.setattr(mcp_server, "ROOT", tmp_path)
    server = mcp_server.create_server(db, LinkedFixture())
    keys = {
        "report_id": path.split("/")[2],
        "revision": 1,
        "memo_id": path.split("/")[-2],
    }

    def call(tool, **kw):
        return asyncio.run(
            server.call_tool("analyst_coverage_" + tool, {**keys, **kw})
        )[1]

    assert call("register", checks=checks(), request_id="coverage-check-01")["created"]
    args = {
        "request_id": "coverage-replay-01",
        "filing": {"mode": REPLAY, "release": fixture("coverage/asml")[0]},
    }
    assert call("import", **args) == call("import", **args)
    view = call("get", mode=REPLAY, as_of=FIRST)
    assert read(c, path, FIRST, REPLAY) == view
    saved = call("export", mode=REPLAY, as_of=FIRST)
    assert saved["snapshot_id"] == view["snapshot_id"]
    assert view["snapshot_id"][:12] in Path(saved["html"]).read_text(encoding="utf8")


def test_company_inbox_routes_to_latest_matching_prior_without_guessing(study):
    c, first, _ = study
    latest = create(c, suffix=" 同季另存")
    create(c, focus="supply")
    release = fixture("coverage/asml")[0]

    def receive(row, mode=REPLAY):
        return c.post("/analyst-coverage/releases", json={"mode": mode, "release": row})

    assert receive({**release, "issuer": "ASML US"}).status_code == 422
    assert receive({**release, "basis": "IFRS"}).status_code == 422
    assert receive(release, "live").status_code == 422
    out = receive(release).json()
    assert out["eligible_notes"] == 2
    assert out["coverage"]["memo_id"] == latest.split("/")[-2]
    assert read(c, first, FIRST, REPLAY)["periods"] == out["coverage"]["periods"]
    assert receive(release).json()["receipt"]["created"] is False
    matched = c.get(first + "/history", params={"mode": REPLAY, "as_of": FIRST}).json()
    assert matched["total"] == 2
    assert [n["memo_id"] for n in matched["notes"]] == [
        latest.split("/")[-2],
        first.split("/")[-2],
    ]


def test_guidance_cannot_retroactively_revise_a_completed_period(study):
    c, path, _ = study
    first, last = fixture("coverage/asml")
    assert add(c, path, last).status_code == 200
    first["obtained_at"] = last["obtained_at"]
    assert add(c, path, first).status_code == 200
    result = read(c, path, SECOND, REPLAY)
    assert result["summary"]["reported"] == 2 and result["summary"]["updated"] == 0
