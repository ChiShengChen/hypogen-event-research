"""Proof of distinction, exact replay and receipt isolation in the workbench."""

from itertools import combinations
from random import Random

import pytest
from fastapi.testclient import TestClient
from test_receipt_inquiry import EVENT, REPORT, P, body, respond
from test_unified import Model

from research.hypogen2.compiler.replay import report
from research.hypogen2.receipts import design
from research_app import receipt_alternatives as extra
from research_app import receipt_boundary as boundary
from research_app import receipt_discovery as disc
from research_app import receipt_inquiry as live
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.schema import Event
from research_app.store import Store


def test_minimum_cardinality_compared_with_enumeration():
    rng = Random(192)
    for n in range(2, 7):
        for _ in range(50):
            initial = {k: [rng.randrange(2) for _ in range(8)] for k in range(n)}
            sig = [rng.randrange(2) for _ in range(8)]
            valid = {i for i in range(8) if rng.randrange(3)}

            def covers(ids, initial=initial, sig=sig):
                return all(
                    any(row[i] != sig[i] for i in ids) for row in initial.values()
                )

            expected = next(
                (
                    m
                    for m in (1, 2)
                    if any(covers(ids) for ids in combinations(valid, m))
                ),
                0,
            )
            chosen = disc._certificate(initial, sig, valid, lambda i: i)
            assert len(chosen) == expected and set(chosen) <= valid
            if chosen:
                assert covers(chosen)


def test_old_fruit_case_needs_two_separate_settlements():
    p = live.Proposal(
        **design.read(design.HERE / "first.json")["open1"]["E08"]["proposal"]
    )
    r = report(design.build(design.read(design.HERE / "cases.json"))["E08"]["view"])
    single = disc.audit(r, p, max_batches=1)
    full = disc.audit(r, p)
    s = full["suggestions"][0]
    assert s["rule"]["formula"] == "MAX(SUM(B*A),SUM(C*A))"
    assert s["outside"] == 0 and s not in single["suggestions"]
    left, right = s["witness"]
    assert (
        left["same"] and right["same"] and set(left["same"]).isdisjoint(right["same"])
    )
    new = disc.local(r, p, full)
    assert len(p.rules) == 4 and len(new.rules) == 6
    for w in (left, right):
        y = live.predictions(
            live.compile_rules(disc.contrast.event_body(r), new),
            new,
            [live.Batch(id="x", rows=w["rows"])],
        )["x"]
        assert w["after"] == y["K5"] and w["same"] == [
            k for k, v in w["before"].items() if v == y["K5"]
        ]
        assert w["before"] == {k: y[k] for k in ("K1", "K2", "K3", "K4")}


def test_single_witness_breaks_consensus():
    p = live.Proposal(**P)
    result = disc.audit(REPORT, p)
    assert result == disc.audit(REPORT, p)
    assert result["tested"] <= disc.LIMIT
    first = result["suggestions"][0]
    assert (
        first["agreement_broken"] > 0
        and first["rule"]["formula"] == "MAX(SUM(A),SUM(B))"
    )
    (w,) = first["witness"]
    assert w["same"] == [] and w["after"] == "1" and set(w["before"].values()) == {"2"}
    assert (
        disc.audit(REPORT, p.model_copy(update={"rules": list(reversed(p.rules))}))[
            "suggestions"
        ][0]["rule"]["formula"]
        == first["rule"]["formula"]
    )


def test_alert_never_changes_selected_or_uses_a_third_read():
    b = body(
        batches=[
            {"id": "a", "rows": [{"A": "3", "B": "2"}]},
            {"id": "b", "rows": [{"A": "1", "B": "0"}, {"A": "0", "B": "1"}]},
        ]
    )
    assert not disc.inspect(REPORT, b)["other_explanations"]
    respond(b, "3")
    expected = boundary.plan(REPORT, b)
    result = disc.inspect(REPORT, b)
    flags = result.pop("other_explanations")
    assert result == expected and len(b.readings) == 1 and result["active"] == ["K2"]
    flag = next(x for x in flags if x["rule"]["formula"] == "MAX(SUM(A),SUM(B))")
    assert flag["ticket"] == "b" and flag["disagreement"] == ["2", "1"]
    check = body(batches=[x.model_dump() for x in b.batches], cross_check=True)
    respond(check, "3")
    assert not disc.inspect(REPORT, check)["other_explanations"]
    respond(check, "2")
    assert not disc.inspect(REPORT, check)["other_explanations"]


def test_wrong_receipt_cannot_trigger_alert_and_missing_does_not_count_as_zero():
    b = body()
    respond(b, "0.4")
    assert not disc.inspect(REPORT, b)["other_explanations"]
    b = body()
    respond(b, None)
    respond(b, "0.2")
    flags = disc.inspect(REPORT, b)["other_explanations"]
    assert flags and all(s["ticket"] is None for s in flags)


def test_api_private_payload_and_schema(tmp_path):
    db = Store(tmp_path / "db")
    rid = db.create(
        Event(
            event_text=EVENT,
            research_target=REPORT["target"],
            research_horizon=REPORT["horizon"],
            as_of="2026-01-01T00:00:00Z",
        ),
        Fixture(),
    )["report_id"]
    model = Model(
        {"rules": [P["rules"][1], {"label": "低者", "formula": "SUM(MIN(A,B))"}]}
    )
    path = f"/reports/{rid}/revisions/1/forecast-translation/unified/receipts"
    with TestClient(create_app(db, model)) as client:
        for endpoint in ("/discover", "/guided"):
            assert (
                client.post(path + endpoint, json=P | {"readings": []}).status_code
                == 422
            )
        result = client.post(path + "/discover", json=P).json()
        assert result["suggestions"] and not model.calls
        out = client.post(path + "/guided", json=P).json()
        assert (
            out["added"] == 1
            and len(out["skipped"]) == 1
            and result == out["discovery"]
        )
        assert out["proposal"]["rules"][:2] == P["rules"]
        req = body()
        key = client.post(path + "/plan", json=req.model_dump()).json()["next"]["key"]
        req.readings.append(live.Reading(key=key, source="發票影本", amount="0.2"))
        assert client.post(path + "/plan", json=req.model_dump()).json()[
            "other_explanations"
        ]
    ((prompt, payload),) = model.calls
    assert prompt == disc.INSTRUCTION and payload["probes"]
    assert set(payload) == {
        "event",
        "period",
        "issuer",
        "existing",
        "fields",
        "target",
        "probes",
    }
    assert payload["existing"] == P["rules"] and payload["event"] == EVENT
    assert all(len(probe) == 4 for probe in payload["probes"])


def test_invalid_adapter_and_no_type_preserving_changes():
    p = live.Proposal(
        **(
            P
            | {
                "rules": [
                    {"label": "甲項", "formula": "SUM(A)"},
                    {"label": "乙項", "formula": "SUM(B)"},
                ]
            }
        )
    )
    assert disc.audit(REPORT, p)["suggestions"] == []
    with pytest.raises(EarningsError):
        disc.guided(REPORT, p, None)
    with pytest.raises(EarningsError):
        disc.guided(REPORT, p, Model({"rules": [P["rules"][0]] * 3}))
    with pytest.raises(EarningsError):
        disc.audit(REPORT, extra.Candidates(**(P | {"rules": P["rules"] * 2})))


def test_preflight_distinguishes_cell_errors_and_cannot_see_answers():
    from pydantic import ValidationError

    from research_app import receipt_preflight as check

    raw = P | {"rules": [*P["rules"], {"label": "容許倒付", "formula": "SUM(A-B)"}]}
    batches = [{"id": "R1", "rows": [{"A": "0.02", "B": "0.03"}]}]
    b = check.Check(proposal=raw, batches=batches)
    out = check.inspect(REPORT, b)
    assert list(out["invalid"]) == ["K3"] and out["invalid"]["K3"]["ticket"] == "R1"
    assert out["proposal"] == P and len(b.proposal.rules) == 3
    with pytest.raises(ValidationError):
        check.Check(proposal=raw, batches=batches, readings=[])
    for bad in (
        batches * 2,
        [{"id": "R2", "rows": [{"A": "-1", "B": "3"}]}],
        [{"id": "R3", "rows": [{"A": "0"}]}],
    ):
        with pytest.raises(EarningsError):
            check.inspect(REPORT, check.Check(proposal=raw, batches=bad))
    two = raw | {"rules": raw["rules"][1:]}
    assert (
        check.inspect(REPORT, check.Check(proposal=two, batches=batches))["proposal"]
        is None
    )
    # No silent re-interpretation of column positions after dropping the only rule using C.
    three = raw | {
        "fields": [*P["fields"], {"label": "額外扣款", "symbol": "C", "unit": "元"}],
        "rules": [*P["rules"], {"label": "容許倒付", "formula": "SUM(A-C)"}],
    }
    b = check.Check(
        proposal=three, batches=[{"id": "R4", "rows": [{"A": "0", "B": "1", "C": "2"}]}]
    )
    assert (
        check.inspect(REPORT | {"event_text": EVENT + "另有額外扣款。"}, b)["proposal"]
        is None
    )


def test_preflight_reports_overflow_and_precision_without_rounding():
    from research_app import receipt_preflight as check

    large = check.Check(
        proposal=P, batches=[{"id": "x", "rows": [{"A": "999999999999", "B": "1"}]}]
    )
    assert "十二位" in check.inspect(REPORT, large)["invalid"]["K1"]["reason"]
    data = P | {
        "fields": [*P["fields"], {"symbol": "C", "label": "加成係數", "unit": "比值"}],
        "rules": [*P["rules"], {"label": "另外加成", "formula": "SUM(A*C)"}],
    }
    small = check.Check(
        proposal=data,
        batches=[{"id": "y", "rows": [{"A": "0.000001", "B": "1", "C": "0.5"}]}],
    )
    assert (
        "六位"
        in check.inspect(REPORT | {"event_text": EVENT + "加成係數。"}, small)[
            "invalid"
        ]["K3"]["reason"]
    )
