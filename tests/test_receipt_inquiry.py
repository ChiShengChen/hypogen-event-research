"""Event isolation, evidence binding, exact arithmetic and query policy."""

from copy import deepcopy
from fractions import Fraction
from itertools import product

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_unified import Model

from research_app import receipt_alternatives as extra
from research_app import receipt_inquiry as live
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.schema import Event
from research_app.store import Store

EVENT = "禾角加工公布年底支付加工支援金，逐張工單的調機補貼與趕工補貼都以元計。"
REPORT = {"target": "禾角加工", "event_text": EVENT, "horizon": "本年度"}
P = {
    "target": "加工支援金",
    "question": "兩種補貼可否同領？",
    "source": "月結清冊及簽核工單",
    "fields": [
        {"symbol": s, "label": n, "unit": "元"}
        for s, n in zip("AB", ("調機補貼", "趕工補貼"), strict=True)
    ],
    "rules": [
        {"label": "合併", "formula": "SUM(A+B)"},
        {"label": "擇高", "formula": "SUM(MAX(A,B))"},
    ],
}
BATCHES = [
    {"id": "first", "rows": [{"A": "0", "B": "1"}]},
    {"id": "good", "rows": [{"A": "0.2", "B": "0.1"}, {"A": "0", "B": "0"}]},
    {"id": "same", "rows": [{"A": "0", "B": "0"}, {"A": "0.200", "B": "0.100"}]},
]
BASE = {"proposal": P, "batches": BATCHES, "complete": True, "budget": 2}


def body(**edits):
    return extra.Inquiry.model_validate(deepcopy(BASE | edits))


def respond(b, amount, **edits):
    key = extra.plan(REPORT, b)["next"]["key"]
    b.readings.append(
        live.Reading.model_validate(
            {"amount": amount, "source": "發票影本", "key": key} | edits
        )
    )
    return extra.plan(REPORT, b)


@pytest.mark.parametrize(
    ("amount", "state", "keep"),
    [
        ("0.3", "singleton", ["K1"]),
        ("0.20000", "singleton", ["K2"]),
        ("0.300001", "conflict", []),
        ("0", "conflict", []),
        (None, "ask", ["K1", "K2"]),
    ],
)
def test_reading_is_exact_not_an_estimate(amount, state, keep):
    b = body()
    data = extra.plan(REPORT, b)
    assert data["next"]["ticket"] == "good"
    assert data["next"]["predictions"] == {"K1": "0.3", "K2": "0.2"}
    assert data["next"]["unique_now"] == 2
    assert "合併" in data["clarification"] and "擇高" in data["clarification"]
    result = respond(b, amount)
    assert result["status"] == state and result["active"] == keep
    if amount is None:
        assert result["next"]["ticket"] == "same"
        again = respond(b, None)
        assert again["status"] == "budget" and again["next"] is None


def test_distinct_holdout_only():
    b = body(cross_check=True)
    result = respond(b, "0.30")
    assert result["status"] == "verify" and result["next"]["ticket"] == "first"
    assert result["next"]["predictions"] == {"K1": "1"}
    assert respond(b, "1")["status"] == "cross_checked"
    only = body(cross_check=True, batches=BATCHES[1:])
    assert respond(only, "0.30")["status"] == "unconfirmed"


@pytest.mark.parametrize(
    ("amount", "status"), [(None, "unconfirmed"), ("0", "conflict")]
)
def test_no_forced_success_on_failed_verification(amount, status):
    b = body(cross_check=True)
    respond(b, "0.30")
    assert respond(b, amount)["status"] == status


def test_no_queries_if_predictions_match():
    data = extra.plan(REPORT, body(batches=BATCHES[:1]))
    assert data["status"] == "indistinguishable" and data["next"] is None
    assert data["active"] == ["K1", "K2"]


@pytest.mark.parametrize(
    "change",
    [
        "fields",
        "quote",
        "id",
        "values",
        "scope",
        "formula",
        "order",
        "budget",
        "guard",
        "answer",
    ],
)
def test_binding_invalidates_out_of_context_replies(change):
    report = deepcopy(REPORT)
    b = body()
    respond(b, None)
    respond(b, "0.3")
    if change == "fields":
        b.proposal.fields.reverse()
    if change == "quote":
        report["event_text"] += "以雙方新約為準。"
    if change == "id":
        b.batches[0].id = "other"
    if change == "values":
        b.batches[0].rows[0]["B"] = "20"
    if change == "scope":
        report["horizon"] = "下年度"
    if change == "formula":
        b.proposal.rules[1].formula = "SUM(MIN(A,B))"
    if change == "order":
        b.readings.reverse()
    if change == "budget":
        b.budget = 1
    if change == "guard":
        b.cross_check = True
    if change == "answer":
        b.readings[0].source = "另一憑證"
    with pytest.raises(EarningsError):
        extra.plan(report, b)


def test_receipt_cannot_reopen_a_terminal_decision():
    b = body()
    respond(b, "0.3")
    b.readings.append(b.readings[0])
    with pytest.raises(EarningsError):
        extra.plan(REPORT, b)


@pytest.mark.parametrize(
    "edits",
    [
        {"complete": False},
        {"batches": BATCHES + BATCHES[:1]},
        {"batches": [{"id": "x", "rows": [{"A": "1"}]}]},
        {"batches": [{"id": "x", "rows": [{"A": "1", "B": "1", "C": "2"}]}]},
    ],
)
def test_incomplete_and_repeated(edits):
    with pytest.raises(EarningsError):
        extra.plan(REPORT, body(**edits))


@pytest.mark.parametrize(
    "bad", ["1e9", "-1", "0.0000001", "1234567890123", "NaN", "1,000", "0%"]
)
def test_reject_malformed_output_or_input(bad):
    with pytest.raises(EarningsError):
        respond(body(), bad)
    b = body()
    b.batches[0].rows[0]["B"] = bad
    with pytest.raises(EarningsError):
        extra.plan(REPORT, b)


@pytest.mark.parametrize(
    "value", [Fraction(-1), Fraction(1, 3), Fraction(10**12), Fraction(1, 10**7)]
)
def test_unreportable_totals_cannot_split_candidates(value):
    with pytest.raises(EarningsError):
        live.exact(value)


@pytest.mark.parametrize(
    "formula",
    [
        "SUM(A+B)",
        "SUM(A)/SUM(B)",
        "MEAN(A+B)",
        "SUM(A*B)",
        "POS(A)",
        "SUM(A+F)",
        "SUM(B)+1",
        "SUM(A-B)",
        "__import__('os')",
    ],
)
def test_invalid_or_unsafe_ledger_rule(formula):
    b = body()
    b.proposal.rules[1].formula = formula
    with pytest.raises(EarningsError):
        extra.plan(REPORT, b)


@pytest.mark.parametrize(
    "edits",
    [
        {"complete": 1},
        {"budget": True},
        {"budget": 3},
        {"batches": []},
        {"batches": BATCHES * 5},
        {"batches": [{"id": "q", "rows": [{"A": 3}]}]},
        {"paid": "13"},
    ],
)
def test_strict_schema(edits):
    with pytest.raises(ValidationError):
        body(**edits)


def test_two_questions_can_need_different_followups():
    # b and c each only isolate a single world. a has no immediate singletons.
    table = {
        k: dict(enumerate(y))
        for k, y in {"a": "0011", "b": "0111", "c": "1101"}.items()
    }
    choose = lambda left, b: live.choose(table, left, table, b)
    assert choose(range(4), 1).ticket == "b"
    plan = choose(range(4), 2)
    assert (plan.ticket, plan.unique, plan.reads) == ("a", 4, 8)
    assert choose([0, 1], 1).ticket == "b" and choose([2, 3], 1).ticket == "c"
    assert live.choose(table, [0, 1], ["a", "c"], 2).ticket is None


def test_full_budget_matches_brute_force_on_small_inventories():
    # Enumerate all tables with three binary tests on four worlds up to bit flip.
    worlds = tuple(range(4))
    partitions = [(0, *p) for p in product((0, 1), repeat=3)]
    for cols in product(partitions, repeat=3):
        plans = {str(i): dict(enumerate(y)) for i, y in enumerate(cols)}

        def quality(policy, cols=cols):
            leaves = [
                (cols[policy[0]][i], cols[policy[1 + cols[policy[0]][i]]][i])
                for i in worlds
            ]
            return sum(leaves.count(y) == 1 for y in leaves), len(set(leaves))

        best = max(quality(p) for p in product(range(3), repeat=3))
        actual = live.choose(plans, worlds, plans, 2)
        assert (actual.unique, actual.leaves) == best


def test_no_hidden_fields_or_cross_event_model_access(tmp_path):
    db = Store(tmp_path / "db")
    rid = db.create(
        Event(
            event_text=EVENT,
            research_target=REPORT["target"],
            research_horizon=REPORT["horizon"],
            as_of="2025-01-01T00:00:00Z",
        ),
        Fixture(),
    )["report_id"]
    model = Model(
        {"proposal": P, "gap": ""},
        {"rules": [P["rules"][0], {"label": "低者", "formula": "SUM(MIN(A,B))"}]},
    )
    path = f"/reports/{rid}/revisions/1/forecast-translation/unified"
    with TestClient(create_app(db, model)) as client:
        before = client.get(path).json()
        api = path + "/receipts"

        def post(route, obj, status=200):
            r = client.post(api + route, json=obj)
            assert r.status_code == status, r.text
            return r.json()

        post("/generate", {"batches": BATCHES}, 422)
        post("/expand", P | {"budget": 1}, 422)
        post(
            "/preview",
            P | {"fields": [{**P["fields"][0], "label": "缺漏欄位"}, P["fields"][1]]},
            422,
        )
        assert post("/generate", {})["proposal"] == P
        assert "擇高" in post("/preview", P)["clarification"]
        expansion = post("/expand", P)
        assert expansion["added"] == 1 and len(expansion["skipped"]) == 1
        assert len(expansion["proposal"]["rules"]) == 3
        body = BASE | {"proposal": expansion["proposal"]}
        q = post("/plan", body)["next"]
        assert q["ticket"] == "good" and len(q["predictions"]) == 3
        b = body | {
            "readings": [{"key": q["key"], "source": "測試記錄", "amount": "0.3"}]
        }
        assert post("/plan", b)["active"] == ["K1"]
        post("/plan", b | {"budget": 1}, 422)
        assert client.get(path).json() == before
    assert len(model.calls) == 2
    assert model.calls[0][1] == {
        "issuer": REPORT["target"],
        "period": REPORT["horizon"],
        "event": EVENT,
    }
    assert model.calls[1][1] == {
        **model.calls[0][1],
        "fields": P["fields"],
        "target": P["target"],
        "existing": P["rules"],
    }


def test_abstain_and_fail_closed():
    assert (
        live.generate(REPORT, Model({"proposal": None, "gap": "無法確認"}))["gap"]
        == "無法確認"
    )
    for adapter in [None, Model({"proposal": P, "gap": "不確定"}), Model({})]:
        with pytest.raises(EarningsError):
            live.generate(REPORT, adapter)
    with pytest.raises(EarningsError):
        extra.extend(REPORT, live.Proposal(**P), Model({"rules": [P["rules"][0]] * 3}))


def _cutoff(amount="3", equal=False):
    from research_app import receipt_boundary as boundary

    rule = "SUM(GE(A,B,A)+GT(B,A,B))"
    p = P | {
        "rules": [
            {"label": "達標付甲否則乙", "formula": rule},
            {"label": "兩項相加", "formula": "SUM(A+B)"},
        ]
    }
    source = body(
        proposal=p,
        batches=[{"id": "a", "rows": [{"A": "3", "B": "3" if equal else "1"}]}],
    )
    step = boundary.plan(REPORT, source)
    assert not step["boundary_questions"]
    source.readings.append(
        live.Reading(key=step["next"]["key"], amount=amount, source="結算")
    )
    return boundary.plan(REPORT, source)


def test_complement_switch_alone_may_not_change_any_payout():
    # At A == B the GE(A,B,A) / GT(B,A,B) branches have equal value.
    assert _cutoff()["active"] == ["K1"]
    assert not _cutoff()["boundary_questions"]


@pytest.mark.parametrize("observed", [False, True])
def test_unseen_equality_gets_a_question_not_a_new_fact(observed):
    from research_app import receipt_boundary as boundary

    p = P | {
        "rules": [
            {"label": "達標付甲", "formula": "SUM(GE(A,B,A))"},
            {"label": "兩項相加", "formula": "SUM(A+B)"},
        ]
    }
    sheets = [
        {"id": "a", "rows": [{"A": "3", "B": "3" if observed else "1"}]},
        {"id": "b", "rows": [{"A": "2", "B": "2"}]},
    ]
    b = body(proposal=p, batches=sheets)
    before = respond(b, "3")
    after = boundary.plan(REPORT, b)
    warnings = after.pop("boundary_questions")
    assert before == after and after["active"] == ["K1"] and len(after["trace"]) == 1
    if observed:
        assert warnings == []
    else:
        (flag,) = warnings
        assert flag["available_ticket"] == "b"
        assert flag["synthetic"] == {
            "row": {"A": "1", "B": "1"},
            "original": "1",
            "alternative": "0",
        }
