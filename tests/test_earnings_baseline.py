import json
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pydantic import ValidationError

from research.industry.selection.panels import RAW, Replay, read, request, sample
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings_baseline import Book
from research_app.store import Store

HERE = Path("research/industry/forecast/baselines")
TEXT = "柏河科技 指引 2025 年營收 10 至 12 億新台幣，毛利率 41% 至 43%。"
ASOF = "2025-04-02T00:00:00Z"
EVENT = "2025-04-01T00:00:00Z"


def book():
    return json.loads((HERE / "sample.json").read_text())


def asml():
    return json.loads(Path("research_app/examples/asml-earnings.json").read_text())


def activate(tmp_path, monkeypatch, data):
    source = tmp_path / "data.json"
    source.write_text(json.dumps(data))
    monkeypatch.setenv("RESEARCH_BASELINE_FILE", str(source))


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.delenv("RESEARCH_BASELINE_FILE", raising=False)
    with TestClient(create_app(Store(tmp_path / "sample.db"), Fixture())) as client:
        yield client


def create(client, event=None):
    payload = event or dict(event_text=TEXT, as_of=ASOF, research_target="柏河科技")
    result = client.post("/events", json=payload)
    assert result.status_code == 200, result.text
    path = "/reports/" + result.json()["report_id"] + "/revisions/1"
    return path, client.get(path).json()


def items(report):
    return report["forecast_translation"]["baselines"]


def test_no_feed_has_scoped_midpoint_without_guessing_eps(api):
    _, parent = create(api)
    (b,) = items(parent)
    assert b["key"]["period_end"] is None and b["key"]["basis"] is None and b["unverified"]
    assert b["values"] == {"revenue": "1100000000", "gross_margin": "0.42", "gross_profit": "462000000"}
    assert "eps_gap" not in b
    for text in (
        TEXT + TEXT.replace("10 至", "8 至"),
        TEXT.replace("柏河科技", "柏河"),
        TEXT.replace("營收", "訂單"),
    ):
        _, other = create(api, dict(event_text=text, as_of=ASOF, research_target="柏河科技"))
        assert not items(other)


def test_frozen_earnings_plan_separates_outlook_guidance_and_quarters(api):
    _, report = create(api, asml())
    q4, q1, fy = items(report)
    assert q4["source"]["kind"] == "internal" and q1["values"]["eps"] == "3.10659898"
    assert fy["drivers"]["revenue"] == "issuer_outlook" and fy["values"]["gross_profit"] == "19250000000"
    assert fy["event_update"]["values"]["gross_profit"] == "16900000000"
    assert fy["event_update"]["deltas"]["gross_profit"] == "-2350000000"
    assert not any("eps_gap" in b for b in items(report))


def test_new_child_pre_event_and_export(api):
    path, parent = create(api)
    url = path + "/forecast-translation/baselines"
    result = api.post(url, json=book() | {"event_at": EVENT})
    assert result.status_code == 200, result.text
    child = result.json()
    assert child["revision"] == 2 and child["parent_revision"] == 1 and api.get(path).json() == parent
    (b,) = items(child)
    assert b["timing"] == "pre_event"
    assert b["values"]["eps"] == "1.6" and b["eps_gap"]["vs_mid"] == "-0.2"
    assert b["sensitivity"]["eps_per_margin_point"] == "0.08"
    assert b["sensitivity"]["margin_to_consensus"] == "0.425"
    update = b["event_update"]
    assert update["values"]["eps"] == "2.096" and update["deltas"]["eps"] == "0.496"
    assert update["eps_gap"]["vs_mid"] == "0.296" and update["eps_gap"]["vs_high"] == "0.246"
    assert update["stress_eps"] == dict(low="1.68", high="2.528", relation="overlap")
    assert "38.636364%" in b["question"]
    assert b["question"] in child["markdown"] and "待核文字" in child["markdown"]
    output = api.get(path[:-1] + "2/forecast-translation.xlsx")
    sheets = load_workbook(BytesIO(output.content))
    values = next(row for row in sheets["財報預估"].values if row[0] == "B1" and row[5] == "稀釋 EPS")
    assert values[6:9] == (1.6, 2.096, 0.496) and values[16:19] == (1.75, 1.85, 0.296)
    assert api.post(url, json=book() | {"event_at": "2025-04-03T00:00:00Z"}).status_code == 422
    assert (
        api.post(path[:-1] + "2/forecast-translation/baselines", json=book() | {"event_at": ASOF}).status_code
        == 422
    )


def test_v20_auto_does_not_send_snapshots_to_generator(tmp_path, monkeypatch):
    data = book()
    for r in data["rows"]:
        r.update(
            issuer="ASML",
            currency="EUR",
            published_at="2024-10-13T00:00:00Z",
            obtained_at="2024-10-13T01:00:00Z",
        )
    # Q3 2024 is too early for any FY2024 actual. Keep only a dated FY2025 consensus.
    data["rows"].pop(0)
    activate(tmp_path, monkeypatch, data)
    model = Replay(request(2), "S4", read(RAW / "a3.json")["S4"])
    with TestClient(create_app(Store(tmp_path / "auto.db"), model)) as client:
        payload = sample("S4").model_dump(mode="json") | dict(
            economic_selection=True, baseline_event_at="2024-10-15T12:00:00Z"
        )
        saved = client.post("/events/auto?generation=v20", json=payload)
        assert saved.status_code == 200, saved.text
        root = f"/reports/{saved.json()['report_id']}/revisions/1"
        report = client.get(root).json()
        (b,) = items(report)
        assert b["references"]["consensus"]["eps"]["mid"] == "1.8"
        assert "eps_gap" not in b and "eps" not in b["values"]
        assert b["event_update"]["values"]["gross_profit"] == "16900000000"
        assert (
            client.post(
                "/events/auto?generation=v20", json=payload | {"baseline_event_at": "2030-01-01T00:00:00Z"}
            ).status_code
            == 422
        )


def test_config_filtered_cache_and_asof_fallback(api, tmp_path, monkeypatch):
    data = book()
    activate(tmp_path, monkeypatch, data)
    root, report = create(api)
    (b,) = items(report)
    assert b["timing"] == "as_of" and "event_update" not in b
    newer = dict(data["rows"][1], low="10", high="12", obtained_at=ASOF)
    data["rows"] += [newer, dict(data["rows"][1], issuer="另一公司")]
    activate(tmp_path, monkeypatch, data)
    assert create(api)[0] == root
    assert "另一公司" not in json.dumps(report, ensure_ascii=False)
    newer.update(published_at=EVENT, obtained_at=EVENT)
    activate(tmp_path, monkeypatch, data)
    new, child = create(api)
    assert new != root and items(child)[0]["eps_gap"]["vs_mid"] == "-9.4"
    assert api.get(root).json() == report


@pytest.mark.parametrize(
    "patch",
    [
        dict(issuer="別家公司"),
        dict(basis="US_GAAP"),
        dict(currency="USD"),
        dict(duration="quarter"),
        dict(period_end="2025-11-30"),
        dict(obtained_at=EVENT),
        dict(obtained_at="2025-04-01T12:00:00Z"),
    ],
)
def test_incompatible_or_late_consensus_never_attaches(api, patch):
    data = book()
    data["rows"][1].update(patch)
    path, _ = create(api)
    response = api.post(path + "/forecast-translation/baselines", json=data | {"event_at": EVENT}).json()
    b = next(b for b in items(response) if b["source"])
    assert "eps_gap" not in b and "eps_gap" not in b.get("event_update", {})


def test_conflict_and_guidance_priority(api):
    path, _ = create(api)
    data = book()
    mid = data["rows"][1]
    data["rows"].extend(
        [
            dict(mid, high="3"),
            dict(mid, kind="issuer_guidance", metric="revenue", low="1050000000", high="1150000000"),
        ]
    )
    child = api.post(path + "/forecast-translation/baselines", json=data | {"event_at": EVENT}).json()
    (b,) = items(child)
    assert b["values"]["eps"] == "1.92" and b["drivers"] == {
        "revenue": "issuer_guidance",
        "gross_margin": "history",
    }
    assert "eps_gap" not in b and any("衝突" in message for message in b["gaps"])


def test_imported_consensus_is_compared_and_frozen_in_scenario(api):
    path, original = create(api, asml())
    csv = (
        "metric,period_end,duration,scope,basis,currency,unit,low,high,available_at\n"
        "eps,2024-12-31,quarter,consolidated,US_GAAP,EUR,currency_per_share,6,6.2,2024-10-11T12:00:00Z"
    )
    result = api.post(
        path.split("/revisions")[0] + "/earnings/consensus",
        json=dict(
            parent_revision=1,
            target="ASML",
            provider="demo",
            source_url="https://vendor.example/eps",
            purpose="historical_replay",
            captured_at="2024-10-12T09:00:00Z",
            csv_text=csv,
        ),
    )
    child = result.json()
    assert result.status_code == 200, child
    cards = child["forecast_translation"]["cards"]
    assert sum("eps_gap" in c for c in cards) == 3
    chosen = next(c for c in cards if c.get("scenario") == "base" and "eps_gap" in c)
    assert chosen["eps_gap"]["vs_mid"] == "0.45216467"
    body = dict(
        card_id=chosen["id"],
        metric="eps",
        tolerance="0.05",
        deadline="2025-01-31T12:00:00Z",
        purpose="historical_replay",
        resolution_source="ASML Q4",
    )
    freeze = api.post(path[:-1] + "2/forecast-translation/register", json=body)
    assert freeze.json()["translation"]["eps_gap"] == chosen["eps_gap"]
    assert api.get(path).json() == original


@pytest.mark.parametrize(
    "patch",
    [
        dict(low="3", high="2"),
        dict(provider=" "),
        dict(source="http://not-https"),
        dict(obtained_at="2020-01-01T00:00:00Z"),
        dict(metric="gross_margin"),
        dict(scope="segment"),
    ],
)
def test_invalid_feed(patch):
    data = book()
    data["rows"][1].update(patch)
    with pytest.raises(ValidationError):
        Book.model_validate(data)


def test_quarter_guidance_requires_matching_period_end(api):
    data = book()
    for row in data["rows"]:
        row.update(period_end="2025-06-30", duration="quarter")
    data["rows"][0]["history"]["period_end"] = "2024-06-30"
    for when in ("2025-06-30", "2025-09-30"):
        event = dict(
            event_text=TEXT.replace("2025 年", f"截至 {when} 止單季"), as_of=ASOF, research_target="柏河科技"
        )
        path, _ = create(api, event)
        updated = api.post(path + "/forecast-translation/baselines", json=data | {"event_at": EVENT}).json()
        row = items(updated)[0]
        assert row["key"]["period_end"] == "2025-06-30"
        if when == "2025-06-30":
            assert row["event_update"]["eps_gap"]["vs_mid"] == "0.296"
        else:
            assert "event_update" not in row


def test_sec_snapshot_converts_consistent_quarter_only():
    from datetime import date, datetime
    from research.industry.forecast.baselines.prepare_sec import prepare
    from benchmarks.earnings_cases import TAGS

    facts = dict(cik=123, entityName="Example", facts={"us-gaap": {}})
    for metric, value in dict(
        revenue=1000, gross=400, operating_income=200, net=160, shares=100, eps=1.6
    ).items():
        tags, unit = TAGS[metric]
        facts["facts"]["us-gaap"][tags[0]] = {
            "units": {
                unit: [
                    dict(
                        form="10-Q",
                        fp="Q2",
                        start="2024-04-01",
                        end="2024-06-30",
                        filed="2024-07-26",
                        accn="0000000123-24-000001",
                        val=value,
                    )
                ]
            }
        }
    args = dict(
        issuer="Example",
        fiscal_quarter="Q2",
        period_end=date(2025, 6, 30),
        tax_rate="0.2",
        obtained_at=datetime.fromisoformat("2024-07-27T03:00:00Z"),
    )
    row = prepare(facts, **args).rows[0]
    assert row.history.opex == 200 and row.history.revenue == 1000 and row.history.net_income == 160
    for change in (
        dict(issuer="AMD"),
        dict(fiscal_quarter="Q3"),
        dict(obtained_at=datetime.fromisoformat("2024-07-26T04:00:00Z")),
    ):
        with pytest.raises(ValueError):
            prepare(facts, **(args | change))
    facts["facts"]["us-gaap"]["EarningsPerShareDiluted"]["units"]["USD/shares"][0]["val"] = 5
    with pytest.raises(ValueError):
        prepare(facts, **args)


def test_direct_eps_guidance_never_becomes_an_independent_model(api):
    path, _ = create(api)
    estimate = book()["rows"][1]
    payload = {
        "rows": [estimate, dict(estimate, kind="issuer_guidance", low="1.8", high="2.0")],
        "event_at": EVENT,
    }
    child = api.post(path + "/forecast-translation/baselines", json=payload).json()
    (b,) = items(child)
    assert b["issuer_eps_gap"]["vs_mid"] == "0.1"
    assert "eps_gap" not in b and "eps" not in b["event_update"]["values"]
