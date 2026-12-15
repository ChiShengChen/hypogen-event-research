"""Additive delivery, per-card rejection, snapshot expiry, financial preview and API cache."""

from copy import deepcopy
from io import BytesIO
import json

from fastapi.testclient import TestClient
from openpyxl import load_workbook
import pytest

from research.adaptive_generation.v20.cases import HERE, payload
from research.industry.forecast import demo
from research_app import enrichment as v, forecast_translation as ft, supply_research
from research_app.adapters import ScenarioCodex, AdapterError
from research_app.api import create_app
from research_app.store import Store


def extra(key, **changes):
    return (
        dict(
            id=key,
            baseline="原廠按原訂配額如期交貨，備援廠維持既有分單。",
            bridge="備援廠替代量乘淨單件毛利，再扣急件成本。",
            flip="若加急費超過替代毛利則營益轉負。",
            rival="客戶可能只補安全庫存。",
            discriminator="核對次季車廠採購變更與取消，原批未撤則補庫仍可能。",
        )
        | changes
    )


class Engine(ScenarioCodex):
    def __init__(self, fail=False):
        self.identity = {"mode": "codex", "prompt_version": 12, "model": "offline"}
        self.calls = []
        self.fail = fail

    def _generate(self, schema, instruction, data):
        self.calls.append(schema)
        if schema is supply_research.SupplyBatch:
            return schema.model_validate_json((HERE / "raw/flow.json").read_bytes())
        assert schema is v.EnrichmentBatch and instruction == v.PROMPT
        if self.fail:
            raise AdapterError("private failure")
        return schema(items=[extra(c["id"]) for c in reversed(data["cards"])])


def pair():
    return {
        "cards": [
            dict(id="x", quotes=[{"quote": "單價為 100 元，合格數量 21 件。"}]),
            dict(id="y", quotes=[{"quote": "淨價為 25 元。"}]),
        ]
    }


@pytest.mark.parametrize(
    "patch,reason",
    [
        ({"baseline": " "}, "empty_or_duplicate"),
        ({"flip": "客戶可能只補安全庫存！"}, "empty_or_duplicate"),
        ({"bridge": "僅有25元"}, "unsupported_number"),
        ({"bridge": "預估１００％"}, "unsupported_number"),
        ({"bridge": "多賺100美元"}, "unsupported_number"),
        ({"bridge": "應多賺一百萬元"}, "unsupported_number"),
        ({"bridge": "轉單 21 台"}, "unsupported_number"),
        ({"bridge": "淨價為100元，若交付21件才計入。"}, None),
        ({"baseline": "同期間、同一產品若沒有本次事件，按原有安排比較。"}, "generic_baseline"),
        ({"baseline": "金額" * 145}, "invalid_length"),
    ],
)
def test_only_cited_literal_and_unit_may_be_reused(patch, reason):
    record = v.audit(pair(), v.EnrichmentBatch(items=[extra("y"), extra("x", **patch)]))
    first, second = record["items"]
    assert first["reason"] == reason and first["accepted"] == (reason is None)
    assert bool(first["supplement"]) == (reason is None)
    assert second["accepted"] and second["id"] == "y"


def test_wrong_duplicate_missing_and_invalid_batch():
    a = v.audit(pair(), v.EnrichmentBatch(items=[extra("y"), extra("y")]))
    assert [x["reason"] for x in a["items"]] == ["missing_id", "duplicate_id"]
    b = v.audit(pair(), v.EnrichmentBatch(items=[extra("x"), extra("z")]))
    assert b["unknown_ids"] == ["z"] and b["items"][0]["accepted"] and not b["items"][1]["accepted"]
    with pytest.raises(ValueError):
        v.EnrichmentBatch(items=[extra("x", prediction="偷換原稿")])
    with pytest.raises(ValueError):
        v.EnrichmentBatch(items=[extra("x")] * 3)


def make_report():
    from research.industry.selection.panels import RAW, read, replay, request

    return replay(request(2), "S2", read(RAW / "a3.json")["S2"], True)


def test_additive_preview_and_revision():
    report = make_report()
    snapshot = deepcopy(report)
    v.attach(report, Engine())
    for key in ("auto_questions", "hypothesis_shortlist", "hypotheses", "perspective_questions"):
        assert report[key] == snapshot[key]
    rows = report["v21"]["items"]
    assert len(rows) == 2 and all(x["accepted"] and x["origin"] == "pending" for x in rows)
    assert all(x["finance"]["financial_impact"] is None for x in rows)
    assert report["forecast_translation"]["cards"][0]["status"] == "needs_inputs"
    preview = demo.supplier(report)
    assert preview["v21"]["financial_impact"]["eps"]["revised"] == "0.6456"
    assert preview["v21"]["break_even"] == preview["break_even_recognized"]
    assert preview["v21"]["consensus_gap"] is None
    assert preview["v21"]["resolution"]["metric"] == "eps"
    assert preview["v21"]["id"] == rows[0]["id"]
    assert not rows[0]["finance"]["financial_impact"]
    report["auto_questions"]["pending"][0]["lead"]["question"] = "變更原題"
    ft.attach(report)
    assert report["v21"]["failure"] == "snapshot_changed"
    assert not any(c.get("supplement") for c in report["forecast_translation"]["cards"])


def test_unusable_evidence_and_empty_candidates():
    report = make_report()
    report["auto_questions"]["pending"][0]["lead"]["evidence_ids"] = ["x"]
    report["evidence"] = [
        dict(
            id="x",
            quote="未來資料",
            kind="disclosure",
            published_at="2099-01-01T01:00:00Z",
            obtained_at="2099-01-01T02:00:00Z",
        )
    ]
    engine = Engine()
    v.attach(report, engine)
    assert report["v21"]["failure"] == "ineligible_evidence" and not engine.calls
    for key in ("auto_questions", "hypothesis_shortlist"):
        report.pop(key)
    ft.attach(report)
    v.attach(report, engine)
    assert report["v21"]["items"] == [] and not engine.calls


def test_http_flag_cache_and_export(tmp_path):
    engine = Engine()
    db = Store(tmp_path / "api.db")
    with TestClient(create_app(db, engine)) as client:
        event = payload("flow").model_dump(mode="json")
        url = "/events/auto?generation=v20"

        def send(**flags):
            res = client.post(url, json=event | flags)
            assert res.status_code == 200, res.text
            return res.json()["report_id"]

        default = send()
        assert "v21" not in db.revision(default, 1)
        assert send(v21_enrichment=False) == default
        assert client.post(url, json=event | dict(v21_enrichment=1)).status_code == 422
        engine.fail = True
        failure = send(v21_enrichment=True)
        doc = db.revision(failure, 1)
        assert doc["v21"]["failure"] == "batch_failed" and "private failure" not in str(doc)
        engine.fail = False
        enriched = send(v21_enrichment=True)
        assert enriched not in {failure, default} and send(v21_enrichment=True) == enriched
        assert engine.calls.count(v.EnrichmentBatch) == 2
        doc = db.revision(enriched, 1)
        assert doc["v21"]["calls"] == 1 and doc["v21"]["items"][0]["accepted"]
        assert doc["v21"]["fingerprint"] == v.digest(v.packet(doc))
        assert "V21 假說補強" in doc["markdown"]
        root = f"/reports/{enriched}/revisions/1"
        assert client.get(root + "/forecast-translation").json() == doc["forecast_translation"]
        xlsx = client.get(root + "/forecast-translation.xlsx")
        book = load_workbook(BytesIO(xlsx.content))
        assert book["V21 補強"]["D2"].value == extra("x")["baseline"]
        child = db.save_child(enriched, 1, doc)
        assert db.revision(enriched, child)["v21"] == doc["v21"]
