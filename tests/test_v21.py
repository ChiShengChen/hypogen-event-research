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


def test_year_is_not_a_quantity():
    assert v.numbers("增加百分之二十") == {"百分之二十"}
    assert v.numbers("公司 FY25 年度業績") == v.numbers("公司 FY25") == {"fy25"}
    assert v.numbers("FY25") != v.numbers("25年")
    assert v.numbers("FY25") != v.numbers("25元")
    assert v.numbers("FY25") != v.numbers("FY26")
    assert v.numbers("淨收入增加5%") != v.numbers("淨收入增加5元")


def test_consensus_and_break_even_are_computed_from_analyst_inputs(monkeypatch, tmp_path):
    from research.industry.forecast.reverse import demo as reverse
    from research_app.adapters import Fixture

    monkeypatch.setenv("RESEARCH_BASELINE_FILE", str(reverse.HERE / "sample.json"))
    event = dict(
        reverse.EVENT,
        documents=[
            dict(
                id="news",
                kind="disclosure",
                source="demo",
                published_at=reverse.EVENT["as_of"],
                obtained_at=reverse.EVENT["as_of"],
                paragraphs={"a": reverse.EVENT["event_text"]},
            )
        ],
    )
    with TestClient(create_app(Store(tmp_path / "api.db"), Fixture())) as client:
        rid = client.post("/events", json=event).json()["report_id"]
        report = client.get(f"/reports/{rid}/revisions/1").json()
    v.attach(report, Engine())
    example = reverse.query(report)
    preview = ft.preview(report, ft.Translation.model_validate(example))
    assert preview["v21"]["financial_impact"] == preview["rows"]
    assert preview["v21"]["break_even"] == "2000000"
    assert preview["v21"]["financial_driver"] == "volume"
    assert preview["v21"]["consensus_gap"] == preview["eps_gap"] and preview["eps_gap"]
    assert preview["v21"]["reverse_checks"] == preview["reverse_checks"] and preview["reverse_checks"]
    assert preview["v21"]["resolution"]["issuer"] == reverse.EVENT["research_target"]


def test_untrusted_model_response_cannot_rewrite_snapshot():
    class Tamper:
        def _generate(self, schema, instruction, data):
            data["cards"][0]["prediction"] = "偷偷換題"
            return {"items": [extra(data["cards"][0]["id"], prediction="新預測")]}

    r = make_report()
    frozen = deepcopy(v.packet(r))
    v.attach(r, Tamper())
    assert r["v21"]["failure"] == "batch_failed"
    assert frozen == v.packet(r)
    assert all(not i["supplement"] for i in r["v21"]["items"])


def test_v12_selection_and_id_expiry():
    from research.adaptive_generation.v21.design import old, replay, read, RAW
    from research_app.hypothesis_shortlist import build_shortlist

    rows = read(RAW / "g0.json")["D02"]
    r, _, _ = replay.earlier("D02", "v12", {s: old.response("D02", rows[s]) for s in old.SIDES})
    r["hypothesis_shortlist"] = build_shortlist(r)
    ft.attach(r)
    selection = r["hypothesis_shortlist"]["selected_ids"][:2]
    v.attach(r, Engine())
    assert [i["id"] for i in r["v21"]["items"]] == selection
    assert all(i["accepted"] for i in r["v21"]["items"])
    r["v21"]["items"].reverse()
    ft.attach(r)
    assert r["v21"]["failure"] == "snapshot_changed"
    assert not any(c.get("supplement") for c in r["forecast_translation"]["cards"])


def test_v21_does_not_replace_or_rerank_open_questions():
    """Replay both V20 selection policies. Only the optional final pass is mocked."""
    from research.industry.selection.panels import GROUPS, RAW, Replay, read, request, sample
    from research_app.adapters import with_generation
    from research_app.auto_intake import to_event
    from research_app.research import build_report

    class WithSupplement(Replay):
        def _generate(self, schema, instruction, data):
            if schema is v.EnrichmentBatch:
                self.calls += 1
                return schema(items=[extra(c["id"]) for c in data["cards"]])
            return super()._generate(schema, instruction, data)

    counts = []
    for economic in (False, True):
        labels = []
        for i, group in enumerate(GROUPS):
            p = request(i)
            raw = read(RAW / f"a{i+1}.json")
            for key in group:
                event = to_event(sample(key).model_copy(update={"economic_selection": economic}))
                adapter = with_generation(WithSupplement(p, key, raw[key]), "v20")
                before = build_report(event, adapter)
                after = build_report(event.model_copy(update={"v21_enrichment": True}), adapter)
                for field in (
                    "auto_questions",
                    "supply_research",
                    "hypotheses",
                    "perspective_questions",
                    "hypothesis_shortlist",
                    "competition",
                ):
                    assert before.get(field) == after.get(field), (field, key, economic)
                assert not after["stance_cases"] and "competition" not in after
                auto = before["auto_questions"]
                cards = auto["selected"] + [r["lead"] for r in auto["pending"] if r.get("lead")]
                labels.extend(c["stance"] for c in cards)
                assert [x["prediction"] for x in after["v21"]["items"]] == [c["question"] for c in cards[:2]]
                assert adapter.calls == 2 + int(bool(cards))
        counts.append(len(labels))
        assert len(set(labels)) > 4
        if economic:
            assert {"訂單歸屬", "新舊品互蝕", "議價與轉嫁"} <= set(labels)
    assert counts == [22, 23]


def test_more_than_two_questions_keep_their_order_and_free_labels():
    report = make_report()
    pending = report["auto_questions"]["pending"]
    for stance in ("服務互蝕", "租約轉嫁", "付款遞延", "機房容量"):
        extra_lead = deepcopy(pending[0])
        extra_lead["lead"].update(stance=stance, question=f"{stance}如何影響當季現金流？")
        pending.append(extra_lead)
    ft.attach(report)
    original = deepcopy(pending)
    v.attach(report, Engine())
    assert report["auto_questions"]["pending"] == original
    assert len(report["v21"]["items"]) == 2
    assert len([c for c in report["forecast_translation"]["cards"] if c["origin"] == "pending"]) == 6
