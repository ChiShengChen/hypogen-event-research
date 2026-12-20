"""Synthetic evidence boundary cases, using the same public operating fixture as Desk."""

import json
from datetime import datetime
from hashlib import sha256

import pytest
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research_app import analyst_core as core
from research_app import analyst_followup as flow
from research_app.analyst_evidence import Source, audit
from research_app.analyst_lookup import OfficialSearch, snapshots
from research_app.desk import server
from research_app.desk.examples import example

GROSS = "東嶼晶材 2025Q3 預期毛利率 14.9%。"
OTHER = "東嶼晶材 2025Q3 業外稅後增額為新台幣12百萬元。"
VOLUME = "東嶼晶材 2025Q3 同口徑出貨量季比1.03倍。"


def document(text=GROSS, **changes):
    d = example()["catalog"][0]
    return Source(
        **(
            {k: d[k] for k in ("source", "published", "obtained", "locator")}
            | {"text": text}
            | changes
        )
    )


def review(*archive, budget=3, policy=None, **options):
    return flow.Review(
        request={**example()["data"], "budget": budget},
        policy={"max_queries": 3, **(policy or {})},
        archive=list(archive),
        **options,
    )


def check(doc, value=14.9):
    d = example()
    d["catalog"][0]["value"] = value
    return flow.investigate(
        flow.Review(request={**d["data"], "catalog": d["catalog"][:1]}, documents=[doc])
    )


@pytest.mark.parametrize(
    "text,value",
    [
        ("未提供毛利率。", 14.9),
        (GROSS, 19.4),
        (GROSS.replace("東嶼晶材", "西峰製造"), 14.9),
        (GROSS.replace("Q3", "Q2"), 14.9),
        (GROSS.replace("毛利率", "營益率"), 14.9),
        (GROSS.replace("毛利率", "營業利益率"), 14.9),
        (GROSS.replace("14.9%", "增加14.9個百分點"), 14.9),
        (GROSS.replace("14.9%", "-14.9%"), 14.9),
        (GROSS.replace("14.9%", "並非14.9%"), 14.9),
        ("東嶼晶材 2025Q3 預期毛利率 9.2%，西峰製造則為 14.9%。", 14.9),
    ],
)
def test_misbound_values_are_never_consumed(text, value):
    result = check(document(text), value)
    assert result["ledger"][0]["status"] == "review"
    assert result["result"].driverEvidence == []
    assert result["result"] == core.analyze(core.AnalystRequest(**example()["data"]))


@pytest.mark.parametrize("text", [GROSS, GROSS.replace("14.9%", "１４．９％")])
def test_exact_offsets_and_original_width(text):
    doc = document("前言\r\n" + text + "\n附件", quote=GROSS)
    out = check(doc)
    row = out["ledger"][0]
    assert (
        row["used"] and row["line"] == 2 and doc.text[row["start"] : row["end"]] == text
    )
    assert row["sha256"] == sha256(doc.text.encode()).hexdigest()
    assert out["result"].singleQuarter["v3"]["eps"] == pytest.approx(0.06519720848)
    assert out["result"] == core.analyze(
        core.AnalystRequest.model_validate(jsonable_encoder(out["request"]))
    )


@pytest.mark.parametrize(
    "field,text,value",
    [
        ("volume_ratio", VOLUME, 1.03),
        ("price_ratio", "東嶼晶材2025Q3實現單價相對上季0.98倍", 0.98),
        ("unit_cost_ratio", "東嶼晶材2025Q3單位成本季比1.02倍", 1.02),
        ("below_delta_m", OTHER, 12),
        ("below_delta_m", OTHER.replace("12", "−12"), -12),
        ("gross_pct", "東嶼晶材 2025年第3季公司指引毛利率為-2.2%。", -2.2),
    ],
)
def test_normalized_financial_fields(field, text, value):
    row = audit(document(text), review().request.packet, field)
    assert row["receipt"].value == value


@pytest.mark.parametrize(
    "changes,reason",
    [
        ({"kind": "estimate"}, "not_original"),
        ({"kind": "actual"}, "not_original"),
        ({"kind": "summary"}, "not_original"),
        ({"obtained": None}, "unknown_date"),
        ({"published": None}, "unknown_date"),
        ({"obtained": "2025-09-21"}, "outside_cutoff"),
        ({"published": "2025-09-14"}, "outside_cutoff"),
        ({"published": "2025-09-11"}, "date_mismatch"),
        ({"sha256": "0" * 64}, "changed_snapshot"),
        ({"quote": "毛利率 14.9%"}, "quote_mismatch"),
        ({"text": "更正公告\n" + GROSS}, "negative_or_correction"),
        ({"text": GROSS + "\n" + GROSS.replace("14.9", "19.4")}, "conflicting_rows"),
        ({"text": GROSS.replace("14.9", "1 4.9")}, "unbound"),
    ],
)
def test_bad_dates_unknown_versions_and_partial_quotes(changes, reason):
    r = check(document(**changes))
    assert r["ledger"][0]["reason"] == reason
    assert not r["request"].catalog


def test_cross_issuer_table_and_page_break():
    packet = review().request.packet.model_copy(update={"code": "1234"})
    text = (
        "公司|季度|指標|數值|單位\n0001|2025Q3|毛利率|14.9|%\n1234|2025Q2|毛利率|3|%\n"
    )
    row = "1234|2025Q3|毛利率|12.1|%"
    assert audit(document(text + row), packet, "gross_pct")["value"] == 12.1
    for full in (
        text + "\f" + row,
        row,
        text + row.replace("%", "百分點"),
        text + row.replace("1234", "1235"),
    ):
        assert audit(document(full), packet, "gross_pct")["status"] == "review"


def test_archive_loop_recomputes_and_replays_without_extra_spend():
    req = review(
        document(),
        document(OTHER, source="https://example.org/b"),
        document(VOLUME, source="https://example.org/c"),
    )
    before = req.model_dump_json()
    r = flow.investigate(req)
    assert [s["field"] for s in r["searches"]] == [
        "gross_pct",
        "below_delta_m",
        "volume_ratio",
    ]
    assert r["initial_eps"] == pytest.approx(-0.024564123706)
    assert r["final_eps"] == pytest.approx(0.18519720848)
    assert r["usage"] == {
        "queries": 3,
        "documents": 3,
        "units": 6,
        "core_reads": 3,
        "historical_reads": 0,
    }
    assert r["result"] == core.analyze(r["request"])
    assert r["result"].research["acquisition_v12"]["budget"] == 0
    assert not r["published"] and req.model_dump_json() == before
    assert flow.investigate(req) == r


@pytest.mark.parametrize(
    "policy,budget,stop",
    [
        ({"max_queries": 0}, 3, "query_limit"),
        ({"max_documents": 0}, 3, "document_limit"),
        ({"max_units": 1}, 3, "cost_limit"),
        ({"min_eps_swing": 100}, 3, "low_value"),
        ({}, 0, "core_limit"),
    ],
)
def test_stops_before_opening_document(policy, budget, stop):
    r = flow.investigate(review(document(), budget=budget, policy=policy))
    assert r["stop"] == stop and r["usage"]["queries"] == 0
    assert r["usage"]["units"] == 0 and r["result"].driverEvidence == []


def test_duplicate_conflict_and_truncation():
    peer = document(source="https://example.org/b")
    rows = flow.investigate(review(document(), peer))["ledger"]
    assert sorted(x["status"] for x in rows) == ["duplicate", "matched"]
    conflict = document(GROSS.replace("14.9", "19.4"), source=peer.source)
    for docs in ((conflict, document()), (document(), conflict)):
        result = flow.investigate(review(*docs))
        assert not result["request"].catalog and {
            r["reason"] for r in result["ledger"]
        } == {"conflict"}
        result = flow.investigate(review(*docs, policy={"max_documents": 1}))
        assert result["stop"] == "incomplete" and not result["request"].catalog
        assert result["usage"]["documents"] == 0 and result["usage"]["units"] == 1


def test_no_peeking_or_accepting_future_receipts():
    clean = flow.investigate(review(document()))
    future = document(GROSS.replace("14.9", "90"), obtained="2025-09-30")
    assert flow.investigate(review(document(), future)) == clean


def test_no_reuse_of_missing_original_as_preaccepted_evidence():
    req = review(document(), budget=1)
    req.request.evidence = [core.model.Evidence(**example()["catalog"][0])]
    r = flow.investigate(req)
    assert r["ledger"][0]["reason"] == "missing_original"
    assert not r["request"].evidence and len(r["request"].catalog) == 1
    assert r["usage"]["core_reads"] == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"max_queries": True},
        {"max_queries": 6},
        {"max_units": -1},
        {"per_query": 1.2},
    ],
)
def test_strict_limits(changes):
    with pytest.raises(ValidationError):
        review(policy=changes)


def on_cutoff(monkeypatch):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2025, 9, 20, 12, tzinfo=tz)

    monkeypatch.setattr(flow, "datetime", Clock)
    monkeypatch.setattr("research_app.analyst_lookup.datetime", Clock)


def test_no_live_in_history_or_on_failure(monkeypatch):
    class Offline:
        calls = 0

        def search(self, query, limit):
            self.calls += 1
            raise TimeoutError("private text")

    service = Offline()
    req = review()
    r = flow.investigate(req, finder=service)
    assert r["stop"] == "historical" and not service.calls
    on_cutoff(monkeypatch)
    r = flow.investigate(req, finder=service)
    assert r["stop"] == "unavailable" and service.calls == 1
    assert r["usage"]["units"] == 1 and "private text" not in str(r)
    assert r["result"] == core.analyze(req.request)


def test_live_search_uses_observed_official_urls_only(monkeypatch):
    url = "https://www.sec.gov/filing"

    class Search:
        def search(self, schema, instruction, data):
            assert set(data) == {"query", "hosts", "limit"}
            hits = [url, url, "https://untrusted.example/a"]
            return schema(urls=[*hits, url + "-unseen"]), [
                {"results": [{"url": u} for u in hits]}
            ]

    def read(mode, contents):
        assert mode == "url" and contents.decode() == url
        return "公告日期：2025-09-12\n" + GROSS

    monkeypatch.setattr("research_app.auto_intake._bounded", read)
    req = review(budget=1)
    on_cutoff(monkeypatch)
    provider = OfficialSearch({"www.sec.gov"}, Search())
    r = flow.investigate(req, finder=provider)
    assert len(r["request"].catalog) == 1 and r["usage"]["documents"] == 1
    assert provider.web_actions == 1 and r["ledger"][0]["source"] == url


def test_archive_files_require_primary_approved_hosts_dates_and_hash(tmp_path):
    d = tmp_path / "sources"
    d.mkdir()
    file = d / "S1.txt"
    file.write_text(GROSS)
    item = {
        "id": "S1",
        "tier": "primary",
        "url": "https://example.org/disclosure",
        "text_path": "sources/S1.txt",
        "published_at": "2025-09-12",
        "fetched_at": "2025-09-12T16:01:00+00:00",
        "content_sha256": document().digest,
    }

    def write():
        (tmp_path / "ledger.json").write_text(json.dumps({"sources": [item]}))

    write()
    assert snapshots(tmp_path, {"elsewhere.org"}) == []
    rows = snapshots(tmp_path, {"example.org"})
    assert str(rows[0].obtained) == "2025-09-13"
    assert flow.investigate(review(*rows))["ledger"][0]["used"]
    file.write_text(GROSS + " changed")
    with pytest.raises(ValueError):
        snapshots(tmp_path, {"example.org"})
    item["text_path"] = "../outside"
    write()
    with pytest.raises(ValueError):
        snapshots(tmp_path, {"example.org"})


def test_desk_roles_source_policy_do_not_write_or_accept_network_options(tmp_path):
    from research_app.api import create_app

    folder = tmp_path / "private"
    server.initialize(folder)
    settings = server.Settings.model_validate_json(
        (folder / "settings.json").read_text()
    )
    keys = json.loads((folder / "onboarding.json").read_text())
    body = jsonable_encoder(review(document()))
    with (
        TestClient(create_app()) as research,
        TestClient(
            server.create_app(settings, folder / "desk.sqlite3"),
            base_url="http://127.0.0.1",
        ) as client,
    ):
        result = research.post(flow.PATH, json=body)
        assert (
            result.status_code == 200 and result.headers["cache-control"] == "no-store"
        )
        assert research.post(flow.PATH, json={**body, "live": True}).status_code == 422
        assert client.post(flow.PATH, json=body).status_code == 401
        for role in ("reader", "reviewer", "analyst"):
            client.headers["Authorization"] = "Bearer " + keys[role]
            response = client.post(flow.PATH, json=body)
            if role != "analyst":
                assert response.status_code == 403
            else:
                assert response.json() == result.json()
        assert client.get("/api/records").json() == []
        checked = response.json()["request"]
        assert client.post(core.PATH, json=checked).json() == result.json()["result"]
        body["archive"][0]["source"] = "https://bad.example.org/test"
        assert client.post(flow.PATH, json=body).status_code == 422


def test_second_issuer_second_year_and_signed_companion():
    from research_app.desk.examples import strategy_example

    data = strategy_example()["submission"]["data"]
    data["packet"]["code"] = "5678"
    data["packet"]["sales"]["brief"]["event"].update(code="5678", issuer="試驗樹脂")
    day = {"published": "2026-08-31", "obtained": "2026-09-02"}
    original = "試驗樹脂預估2026年第三季毛利率為15.1%。"
    doc = document("東嶼晶材2026Q3毛利率2%。" + original + "明年另議。", **day)
    for policy in ("v12", "v13"):
        req = flow.Review(
            request={**data, "budget": 2, "research_options": {"stopping": policy}},
            archive=[doc],
            policy={"max_queries": 1},
        )
        out = flow.investigate(req)
        row = out["ledger"][0]
        assert (
            row["quote"] == original and doc.text[row["start"] : row["end"]] == original
        )
        assert out["usage"]["historical_reads"] + out["usage"]["core_reads"] <= 2
        assert out["request"].catalog[0].value == 15.1
        assert out["result"] == core.analyze(out["request"])
        assert row["disclosure"] == "guidance"


@pytest.mark.parametrize(
    "line,reason",
    [
        (GROSS.replace("Q3", "Q2"), "wrong_period"),
        (GROSS.replace("毛利率", "營益率"), "wrong_metric"),
        (GROSS.replace("14.9%", "並非14.9%"), "negative_or_correction"),
        ("東嶼晶材 2025Q3 預期毛利率 9.2%，西峰製造則為 14.9%。", "ambiguous_values"),
    ],
)
def test_actionable_review_reasons(line, reason):
    assert check(document(line))["ledger"][0]["reason"] == reason


def test_version_dedup_and_cost_threshold():
    body = review(document(), document(), policy={"max_documents": 1, "max_queries": 1})
    out = flow.investigate(body)
    assert out["usage"]["documents"] == 1 and out["ledger"][0]["used"]
    r = flow.investigate(review(document(), policy={"eps_cost_per_unit": 0.055}))
    assert r["stop"] == "low_value" and r["usage"]["queries"] == 0
    a = flow.investigate(
        review(document(), policy={"max_units": 4, "per_query": 2, "per_document": 2})
    )
    assert a["usage"]["units"] == 4 and a["stop"] == "cost_limit"


def test_submitted_conflicts_do_not_get_replaced_silently():
    e = example()
    other = document(GROSS.replace("14.9", "11.3"), source="https://example.org/other")
    req = flow.Review(
        request={**e["data"], "catalog": e["catalog"][:1]},
        documents=[document(), other],
        archive=[document()],
        policy={"max_queries": 5},
    )
    r = flow.investigate(req)
    assert r["request"].catalog == [] and r["result"].driverEvidence == []
    assert r["ledger"][0]["reason"] == "conflict"
    assert not any(q["field"] == "gross_pct" for q in r["searches"])


def test_tabular_context_cannot_jump_columns():
    text = "公司\t季度\t指標\t數值\t單位\n東嶼晶材\t2025Q3\t毛利率\t14.9\t%"
    assert check(document(text))["ledger"][0]["header_line"] == 1
    assert not check(document(text.replace("指標\t數值", "數值\t指標")))[
        "request"
    ].catalog
    assert not check(document(text.replace("14.9", "1 4.9")))["request"].catalog


def test_volume_and_unrelated_price_do_not_bypass_accounting():
    # A unit-cost signal implies an inconsistent margin with these volumes.
    cost = document(
        "東嶼晶材2025Q3單位成本季比2.3倍", source="https://example.org/cost"
    )
    r = flow.investigate(
        review(document(), document(VOLUME), cost, budget=5, policy={"max_queries": 5})
    )
    assert "unit_cost_ratio" not in [x.field for x in r["request"].catalog]
    assert "inconsistent" in [x["reason"] for x in r["ledger"]]


def test_guidance_and_untrusted_payloads():
    d = example()
    d["data"]["packet"]["guide"] = {"gross_pct": [13.3, 16.4], "locator": "估算範圍"}
    r = flow.investigate(
        flow.Review(
            request={**d["data"], "catalog": d["catalog"][:1]}, documents=[document()]
        )
    )
    assert not r["request"].catalog and r["ledger"][0]["reason"] == "existing_guidance"
    for value in (
        "http://example.org",
        "https://example.org:8000",
        "https://guest@example.org",
    ):
        with pytest.raises(ValidationError):
            document(source=value)
    for obj in (
        {"history": []},
        {"actual": 1.2},
        {"request_id": "x"},
        {"live": True},
        {"provider": "url"},
    ):
        with pytest.raises(ValidationError):
            flow.Review(request=example()["data"], **obj)
