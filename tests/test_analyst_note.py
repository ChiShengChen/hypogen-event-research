"""Exercise the revision-bound research workflow without network or model credentials."""

import asyncio
import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from research.adaptive_generation.v18.examples import Example, sample
from research_app.adapters import LinkedFixture
from research_app.analyst_export import document
from research_app.analyst_note import Request, build, visible
from research_app.api import create_app
from research_app.store import Store


def event(name="asml-earnings"):
    return json.loads(Path(f"research_app/examples/{name}.json").read_text())


def create(client, name="asml-earnings"):
    response = client.post("/events", json=event(name))
    assert response.status_code == 200, response.text
    return f"/reports/{response.json()['report_id']}/revisions/1"


@pytest.fixture
def workbench(tmp_path, monkeypatch):
    actors = {
        role: {"role": role, "token_sha256": sha256(role.encode()).hexdigest()}
        for role in ("author", "reviewer", "approver")
    }
    monkeypatch.setenv("RESEARCH_MEMO_IDENTITIES", json.dumps(actors))
    with TestClient(
        create_app(Store(tmp_path / "workbench.db"), LinkedFixture())
    ) as client:
        yield client


def test_earnings_replay_keeps_guidance_separate_from_consensus(workbench):
    c = workbench
    root = create(c)
    report = c.get(root).json()
    url = root + "/analyst-notes"
    result = c.post(url, json={"focus": "earnings"}).json()
    note = result["memo"]
    assert result["status"] == "draft" and note["author"] is None
    assert len(note["observed"]) == 3 and len(note["scenarios"]) == 6
    assert {x["scenario"] for x in note["scenarios"]} == {"基準", "偏空", "偏多"}
    first, outlook, margin = note["observed"]
    assert (first["prior"], first["current"], first["relation"]) == (
        "公司指引",
        "公布實績",
        "高於區間",
    )
    assert first["delta"] == "+467,000,000 EUR"
    assert outlook["current"] == "公司指引" and outlook["relation"] == "區間相交"
    assert margin["delta"] == "-3 個百分點"
    assert all(not row["consensus"] for row in note["observed"])
    assert any("市場共識" in g for g in note["gaps"])
    # The first source numbers are exact, but their ratio is rounded.
    assert [x["value"] for x in note["metrics"]] == ["約 -52.70%", "約 53.17%"]
    sources = {x["tag"]: x for x in note["sources"]}
    assert all("asml-q4:actual" != x["id"] for x in sources.values())
    for group in ("observed", "scenarios", "angles", "metrics", "edges"):
        for row in note[group]:
            assert row["refs"] and set(row["refs"]) <= sources.keys()
    saved = url + "/" + result["memo_id"]
    assert c.post(url, json={"focus": "earnings", "use_model": False}).json() == result
    assert c.get(saved).json() == result and c.get(root).json() == report
    assert len(c.get(url).json()["notes"]) == 1
    assert c.get(saved.replace("analyst-notes", "revision-memos")).status_code == 404
    assert c.get(saved.replace("/revisions/1/", "/revisions/2/")).status_code == 404
    response = c.get(saved + "/exports/html")
    assert "default-src 'none'" in response.headers["content-security-policy"]
    assert "[UNSOURCED]" in response.text and "摘要" in response.text
    assert "7,088" not in response.text
    assert all(
        f'href="#{tag}"' in response.text and f'id="{tag}"' in response.text
        for tag in first["refs"]
    )


@pytest.mark.parametrize("name", ["nvidia-h20", "intel-high-na", "asml-q3"])
def test_relationships_are_not_orders(workbench, name):
    url = create(workbench, name) + "/analyst-notes"
    note = workbench.post(url, json={"focus": "supply"}).json()["memo"]
    assert note["edges"] and not note["scenarios"]
    assert note["angles"][0]["rival"] and note["angles"][0]["falsifier"]
    assert "訂單移轉" in document(
        {"memo": note, "memo_id": "a" * 64, "status": "draft"}
    )


def test_excludes_ambiguous_late_missing_and_simulated_paragraphs(workbench):
    report = workbench.get(create(workbench)).json()
    first = report["evidence"][0]
    for changes in (
        {"kind": "scenario"},
        {"synthetic": True},
        {"obtained_at": "invalid"},
        {"obtained_at": "2100-01-01T00:00:00Z"},
        {"published_at": "2100-01-01T00:00:00Z"},
        {"source": " "},
        {"quote": ""},
    ):
        assert not visible({**report, "evidence": [{**first, **changes}]})
    report["evidence"].append(first)
    assert first["id"] not in visible(report)
    note = build(report, Request(focus="earnings"))
    assert not note["metrics"] and not note["observed"] and not note["scenarios"]
    assert note["gaps"]
    assert not any(x["id"] == first["id"] for x in note["sources"])


def test_does_not_render_corrupt_cached_math(workbench):
    report = workbench.get(create(workbench)).json()
    report["earnings"]["quarters"][0]["scenarios"]["base"]["revised"]["eps"] = "222222"
    report["disclosed_calculations"][0]["value"] = "999999"
    report["disclosed_calculations"][1]["formula"] = "invented"
    note = build(report, Request(focus="earnings"))
    assert not note["metrics"] and not note["scenarios"]
    assert len(note["observed"]) == 3 and any("重算" in g for g in note["gaps"])


def test_existing_auto_questions_stay_unverified_without_disclosures(tmp_path):
    with TestClient(create_app(Store(tmp_path / "db"), Example("costco"))) as c:
        x = c.post(
            "/events/auto",
            json=sample("costco").model_dump(mode="json", exclude_none=True),
        ).json()
        root = f"/reports/{x['report_id']}/revisions/1"
        item = c.post(root + "/analyst-notes", json={}).json()
        note = item["memo"]
        assert not note["sources"] and not note["observed"] and note["gaps"]
        assert "[UNSOURCED]" in document(item)
        question = c.get(root).json()["auto_questions"]["selected"][0]
        assert note["angles"][0]["question"] == question["counter_question"]
        assert note["angles"][0]["rival"] == question["rival"]


def test_document_escapes_external_material_and_rejects_active_links(workbench):
    report = workbench.get(create(workbench)).json()
    for row in report["evidence"]:
        row.update(
            quote="</script><img src=x onerror=alert(1)>", source="javascript:alert(1)"
        )
    report["event_text"] = "<script>attack()</script>"
    note = build(report, Request(focus="supply"))
    html = document(
        {"memo": {**note, "author": "<img>"}, "memo_id": "b" * 64, "status": "draft"}
    )
    assert (
        "<script" not in html and "<img" not in html and 'href="javascript:' not in html
    )
    assert "&lt;img" in html and "&lt;script&gt;" in html


def token(role):
    return {"Authorization": "Bearer " + role}


def test_role_conflict_gap_and_freeze_rules(workbench):
    c = workbench
    url = create(c) + "/analyst-notes"
    body = {"decision": "approved", "note": "測試覆核", "conflict_check": "clear"}
    assert c.post(url, json={}, headers=token("reviewer")).status_code == 403
    assert c.post(url, json={}, headers=token("invalid")).status_code == 401
    for focus, author in (("supply", False), ("earnings", True), ("supply", True)):
        draft = c.post(
            url, json={"focus": focus}, headers=token("author") if author else {}
        ).json()
        sign = url + "/" + draft["memo_id"] + "/signoffs"
        assert c.post(sign, json=body).status_code == 401
        assert c.post(sign, json=body, headers=token("author")).status_code == 403
        assert c.post(sign, json=body, headers=token("approver")).status_code == 422
        assert (
            c.post(
                sign,
                json={**body, "conflict_check": "unresolved"},
                headers=token("reviewer"),
            ).status_code
            == 422
        )
        assert (
            c.post(sign, json=body, headers=token("reviewer")).json()["status"]
            == "reviewed"
        )
        final = c.post(sign, json=body, headers=token("approver"))
        if not author or focus == "earnings":
            assert final.status_code == 422
        else:
            assert not draft["memo"]["observed"] and not draft["memo"]["scenarios"]
            assert final.json()["status"] == "approved_internal"
            assert c.post(sign, json=body, headers=token("reviewer")).status_code == 422
            assert (
                "僅限內部使用"
                in c.get(sign.removesuffix("signoffs") + "exports/html").text
            )


class LocalWriter(LinkedFixture):
    def __init__(self):
        super().__init__()
        self.calls = []
        self.override = {}

    def _generate(self, schema, instruction, data):
        self.calls.append(deepcopy(data))
        source = next(iter(data["sources"]))
        row = {
            "source": source,
            "anchor": data["sources"][source][:18],
            "thesis": "交付支撐當季營收",
            "rival": "客戶延後採購",
            "falsifier": "若訂單回升應撤回",
            "question": "交期是否已重訂？",
        }
        return schema.model_validate(
            {"headline": "訂單與當季營收走向不同", "angles": [{**row, **self.override}]}
        )


def test_model_opt_in_validates_before_saving(tmp_path):
    writer = LocalWriter()
    with TestClient(create_app(Store(tmp_path / "db"), writer)) as c:
        root = create(c)
        url = root + "/analyst-notes"
        assert c.post(url, json={"use_model": "true"}).status_code == 422
        assert c.post(url, json={"focus": "unknown"}).status_code == 422
        assert c.post(url, json={"focus": "earnings"}).status_code == 200
        assert not writer.calls
        args = {"focus": "earnings", "use_model": True}
        result = c.post(url, json=args).json()
        assert len(writer.calls) == 1
        sent = writer.calls[0]
        assert set(sent) == {"issuer", "event", "horizon", "as_of", "focus", "sources"}
        assert len(sent["sources"]) <= 12 and all(
            len(v) <= 1200 for v in sent["sources"].values()
        )
        row = result["memo"]["angles"][0]
        assert row["anchor"] in sent["sources"][row["refs"][0]]
        for changes in (
            {"anchor": "這不是資料裡面的引文"},
            {"source": "S999"},
            {"thesis": "新增３３％的假設"},
            {"rival": "建議買進股票"},
            {"question": "目標價合理嗎？"},
        ):
            writer.override = changes
            assert c.post(url, json=args).status_code == 422
        assert len(c.get(url).json()["notes"]) == 2
        report = c.get(root).json()
        report["evidence"][0]["availability_basis"] = "vendor_point_in_time"
        writer.override = {}
        build(report, Request(use_model=True), writer)
        assert (
            report["evidence"][0]["quote"] not in writer.calls[-1]["sources"].values()
        )


def test_missing_writer_fails_without_fallback(workbench):
    url = create(workbench) + "/analyst-notes"
    assert workbench.post(url, json={"use_model": True}).status_code == 422
    assert workbench.get(url).json() == {"notes": []}


def test_mcp_export_uses_same_frozen_draft(tmp_path, monkeypatch):
    from research_app import mcp_server

    monkeypatch.delenv("RESEARCH_MEMO_AUTHOR_TOKEN", raising=False)
    monkeypatch.setattr(mcp_server, "ROOT", tmp_path)
    db = Store(tmp_path / "mcp.db")
    writer = LocalWriter()
    server = mcp_server.create_server(db, writer)

    def call(tool, **args):
        return asyncio.run(server.call_tool(tool, args))[1]

    with TestClient(create_app(db, writer)) as c:
        root = create(c)
        keys = {"report_id": root.split("/")[2], "revision": 1}
        args = {**keys, "request_id": "analyst-note-test-01", "focus": "earnings"}
        created = call("analyst_note_create", **args)
        assert created == call("analyst_note_create", **args)
        keys["memo_id"] = created["memo_id"]
        saved = call("analyst_note_get", **keys)
        assert saved == c.get(root + "/analyst-notes/" + keys["memo_id"]).json()
        exported = call("analyst_note_export", **keys)
        assert Path(exported["html"]).read_text(encoding="utf8") == document(saved)
        assert not writer.calls


def test_fails_closed_when_references_misstate_amount_or_currency(workbench):
    report = workbench.get(create(workbench)).json()
    row = next(s for s in report["evidence"] if s["id"] == "asml-q3:actual")
    row["quote"] = row["quote"].replace("歐元", "美元")
    item = build(report, Request(focus="earnings"))
    assert not item["metrics"] and len(item["observed"]) == 2
    assert any("單位" in g for g in item["gaps"])
    assert "高於公司指引" not in item["headline"]


def test_supply_ai_only_receives_product_sources(workbench):
    report = workbench.get(create(workbench)).json()
    writer = LocalWriter()
    note = build(report, Request(focus="supply", use_model=True), writer)
    assert set(writer.calls[0]["sources"]) == {
        t for row in note["edges"] for t in row["refs"]
    }
    report["supply_edges"] = []
    note = build(report, Request(focus="supply"))
    assert note["gaps"] and not note["sources"]


def test_vendor_paragraph_is_not_reprinted(workbench):
    report = workbench.get(create(workbench)).json()
    first = report["evidence"][0]
    first["availability_basis"] = "vendor_point_in_time"
    note = build(report, Request(focus="earnings"))
    assert all(s["quote"] != first["quote"] for s in note["sources"])
    assert any("原供應商" in s["quote"] for s in note["sources"])


def test_bridge_and_consensus_have_distinct_comparators(workbench):
    from decimal import Decimal

    report = workbench.get(create(workbench)).json()
    inputs = report["earnings"]["inputs"]
    ref = next(row for row in inputs["references"] if row["kind"] == "issuer_guidance")
    # Synthetic provider deliberately uses the same range. Preserve the two labels.
    source = next(
        row for row in report["evidence"] if row["id"] == ref["evidence_ids"][0]
    )
    report["evidence"].append(
        {
            **source,
            "id": "demo:consensus",
            "source": "test vendor",
            "availability_basis": "vendor_point_in_time",
        }
    )
    inputs["references"].append(
        {
            **ref,
            "kind": "consensus",
            "provider": "Test Panel",
            "evidence_ids": ["demo:consensus"],
        }
    )
    note = build(report, Request(focus="earnings"))
    assert {x["prior"] for x in note["observed"] if x["actual"]} == {
        "公司指引",
        "市場共識 · Test Panel",
    }
    assert any("部分指標" in s for s in note["gaps"])
    for case in note["scenarios"]:
        change = {k: Decimal(v.replace(",", "")) for k, v in case["changes"].items()}
        assert change["gross_profit"] - change["opex"] == change["operating_income"]


def test_unlinked_generic_mechanism_is_not_attributed_to_first_document(workbench):
    report = workbench.get(create(workbench, "intel-high-na")).json()
    note = build(report, Request(focus="event"))
    assert note["context"] and note["gaps"]
    assert not note["angles"][0]["refs"]
    assert note["context"][0] in {x["tag"] for x in note["sources"]}
