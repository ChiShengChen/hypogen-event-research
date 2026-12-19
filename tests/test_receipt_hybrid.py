"""The free call cannot see probes. The guided call cannot discard that first rule."""

from copy import deepcopy
from fractions import Fraction

import pytest
from fastapi.testclient import TestClient
from test_receipt_inquiry import EVENT, REPORT, P
from test_unified import Model

from research_app import receipt_hybrid as mix
from research_app.adapters import AdapterError, Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.schema import Event
from research_app.store import Store

FIRST = {"label": "逐列只計調機", "formula": "SUM(A)"}
SECOND = {"label": "趕工只計最高一筆，調機照付", "formula": "SUM(A)+PEAK(B)"}


def run(*answers, guided=True):
    m = Model(*answers)
    result = mix.extend(REPORT, mix.base.Proposal(**P), m, guided=guided)
    return result, m.calls


def test_protected_slot_and_control_are_matched():
    answers = ({"rules": [FIRST]}, {"rules": [SECOND]})
    a, calls = run(*answers)
    b, plain = run(*answers, guided=False)
    assert a["proposal"] == b["proposal"] == P | {"rules": [*P["rules"], FIRST, SECOND]}
    assert calls[0] == plain[0] and plain[0][0] == plain[1][0] == mix.FREE
    assert calls[1][0] == mix.GUIDED
    assert "contrasts" not in calls[0][1] and "contrasts" not in plain[1][1]
    assert plain[1][1]["existing"] == P["rules"] + [FIRST]
    assert calls[1][1] == {**plain[1][1], "contrasts": a["steps"][1]["contrasts"]}
    assert a["steps"][1]["splits"] == [{"pair": 1, "left": "6", "right": "5"}]
    assert not b["steps"][1]["splits"]
    assert not a["steps"][0]["contrasts"]


@pytest.mark.parametrize(
    "bad",
    [
        {"rules": [SECOND, FIRST]},
        {"rules": [FIRST]},
        {"rules": [{"label": "混合粒度", "formula": "A+SUM(B)"}]},
        AdapterError("offline"),
        OSError("timeout"),
    ],
)
def test_failed_second_preserves_valid_first(bad):
    out, calls = run({"rules": [FIRST]}, bad)
    assert len(calls) == 2 and out["proposal"]["rules"] == P["rules"] + [FIRST]
    assert out["added"] == 1 and out["skipped"] and not out["steps"][1]["added"]
    assert not out["steps"][1]["splits"]


def test_abstain_duplicate_and_malformed_first_are_distinct():
    for answer in ({"rules": []}, {"rules": [P["rules"][0]]}):
        out, calls = run(answer, {"rules": [FIRST]})
        assert calls[1][1]["existing"] == P["rules"]
        assert not out["steps"][0]["added"] and out["steps"][1]["added"]
    m = Model({"rules": [FIRST, SECOND]})
    with pytest.raises(EarningsError):
        mix.extend(REPORT, mix.base.Proposal(**P), m)
    assert len(m.calls) == 1
    with pytest.raises(EarningsError):
        mix.extend(REPORT, mix.base.Proposal(**P), None)


def test_pairs_are_real_equalities_no_reordered_rows_and_no_artificial_constraints():
    for width in range(1, 7):
        for _change, col, left, right in mix._pairs(width):
            assert sorted(left) != sorted(right)
            assert 0 <= col < width
            for a, b in zip(left, right, strict=True):
                assert all(a[i] == b[i] for i in range(width) if i != col)
    p = mix.base.Proposal(**P)
    before = deepcopy(p)
    examples = mix.contrasts(REPORT, p)
    assert examples == mix.contrasts(REPORT, p) and 1 <= len(examples) <= 2
    for e in examples:
        assert set(e) == {"change", "column", "left", "right", "totals"}
        for k, tree in mix.base.compile_rules(EVENT, p).items():
            sides = []
            for side in ("left", "right"):
                rows = [{"A": Fraction(a), "B": Fraction(b)} for a, b in e[side]]
                sides.append(mix.base.math.evaluate(tree, rows))
            assert sides[0] == sides[1] == Fraction(e["totals"][int(k[1:]) - 1])
    assert p == before and not mix.separates(REPORT, p, examples)


def test_no_pair_returns_empty_instead_of_spurious_certificate():
    p = mix.base.Proposal(
        **(
            P
            | {
                "fields": P["fields"][:1],
                "rules": [FIRST, {"label": "單列最高", "formula": "PEAK(A)"}],
            }
        )
    )
    assert not mix.contrasts(REPORT, p)
    out = mix.extend(REPORT, p, Model({"rules": []}, {"rules": []}))
    assert out["added"] == 0 and not out["steps"][1]["contrasts"]


def test_endpoint_rejects_evidence_and_does_not_mutate_report(tmp_path):
    db = Store(tmp_path / "store")
    rid = db.create(
        Event(
            event_text=EVENT,
            research_target=REPORT["target"],
            research_horizon=REPORT["horizon"],
            as_of="2026-01-01T00:00:00Z",
        ),
        Fixture(),
    )["report_id"]
    path = f"/reports/{rid}/revisions/1/forecast-translation/unified"
    m = Model(*[{"rules": [r]} for r in (FIRST, SECOND, FIRST, SECOND)])
    with TestClient(create_app(db, m)) as client:
        before = client.get(path).json()
        for mode in ("hybrid", "double"):
            url = path + "/receipts/" + mode
            for key in ("batches", "readings", "contrasts", "paid"):
                assert client.post(url, json=P | {key: []}).status_code == 422
            data = client.post(url, json=P).json()
            assert data["added"] == 2
            assert bool(data["steps"][1]["contrasts"]) == (mode == "hybrid")
        assert client.get(path).json() == before
    assert len(m.calls) == 4
    for i, (_, payload) in enumerate(m.calls):
        keys = {"event", "period", "issuer", "fields", "target", "existing"}
        assert set(payload) == (keys | {"contrasts"} if i == 1 else keys)


def test_same_bills_trigger_an_unobserved_question_without_changing_evidence():
    from test_receipt_inquiry import body

    from research_app import receipt_clarification as ask
    from research_app import receipt_discovery as old

    b = body(batches=[{"id": "private-ticket", "rows": [{"A": "999", "B": "0"}]}])
    previous = old.inspect(REPORT, b)
    after = ask.plan(REPORT, b)
    q = after.pop("clause_question")
    assert previous == after and not after["trace"] and after["next"] is None
    assert q["distinct"] == q["candidates"] == 2
    assert "調機補貼" in q["question"] and "趕工補貼" in q["question"]
    assert "999" not in str(q) and "private-ticket" not in str(q)
    batch = mix.base.Batch(id="x", rows=q["rows"])
    predictions = mix.base.predictions(
        mix.base.compile_rules(EVENT, b.proposal), b.proposal, [batch]
    )
    assert (
        predictions["x"] == q["predictions"]
        and len(set(predictions["x"].values())) == 2
    )
    assert ask.plan(REPORT, body())["clause_question"] is None


def test_tie_follow_up_never_overrides_a_discriminating_or_missing_receipt():
    from test_receipt_inquiry import body, respond

    from research_app import receipt_clarification as ask

    b = body(budget=1)
    respond(b, None)
    result = ask.plan(REPORT, b)
    assert result["status"] == "budget" and result["clause_question"] is None
    same = P | {"rules": [P["rules"][0], {"label": "換個順序", "formula": "SUM(B+A)"}]}
    result = ask.plan(REPORT, body(proposal=same))
    assert result["status"] == "indistinguishable" and result["clause_question"] is None
    b = body()
    respond(b, "0.2")
    assert ask.plan(REPORT, b)["clause_question"] is None
