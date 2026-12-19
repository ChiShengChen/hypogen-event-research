"""Check input-only generation, revalidated recovery and read-only workbench paths."""

from fractions import Fraction

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_receipt_inquiry import EVENT, REPORT, P, body
from test_unified import Model

from research.hypogen2.synthesis import trial
from research_app import receipt_induction as api
from research_app import receipt_synthesis as gen
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.schema import Event
from research_app.store import Store


def evidence(amount="3"):
    return api.Evidence(
        fields=P["fields"],
        bills=[
            {
                "id": "bill",
                "rows": [{"A": "1", "B": "2"}, {"A": "3", "B": "2"}],
                "amount": amount,
            }
        ],
    )


def test_without_seeds_and_additional_bill():
    request = evidence()
    r = api.inspect(REPORT, request)
    assert [a["formula"] for a in r["proposals"]] == ["SUM(MIN(A,B))", "PEAK(MAX(A,B))"]
    assert all(
        a["amounts"] == ["3"] and a["origin"] == "grammar" for a in r["proposals"]
    )
    assert r["example"] == {"rows": [{"A": "4", "B": "6"}], "amounts": ["4", "6"]}
    request.bills.append(api.Bill(id="next", rows=r["example"]["rows"], amount="4"))
    revised = api.inspect(REPORT, request)
    assert revised["proposals"][0]["formula"] == "SUM(MIN(A,B))"
    assert all(v["amounts"] == ["3", "4"] for v in revised["proposals"])
    assert "PEAK(MAX(A,B))" not in [v["formula"] for v in revised["proposals"]]


def test_no_invented_offset_and_all_fields_used():
    assert api.inspect(REPORT, evidence("9"))["state"] == "no_fit"
    b = evidence()
    b.fields[0].unit = "件"
    assert not api.inspect(REPORT, b)["proposals"]
    b.fields[1].unit = "元/件"
    b.bills[0].amount = "8"
    assert api.inspect(REPORT, b)["proposals"][0]["formula"] == "SUM((A*B))"
    with pytest.raises(ValidationError):
        api.Evidence(**b.model_dump(), rules=P["rules"])


@pytest.mark.parametrize("amount", ["-2", "3.0000001", "3e0", "3,000", "NaN"])
def test_no_rounding_or_malformed_records(amount):
    with pytest.raises(EarningsError):
        api.inspect(REPORT, evidence(amount))


def test_exact_fractions_and_zero():
    b = evidence()
    b.bills[0].rows = [{"A": "0.01", "B": "0.25"}]
    b.bills[0].amount = "0.260000"
    r = api.inspect(REPORT, b)
    assert r["proposals"][0]["amounts"] == ["0.26"]
    b.bills[0].amount = "0"
    assert api.inspect(REPORT, b)["proposals"][0]["amounts"] == ["0"]


def test_columns_must_match_notice_and_each_row():
    b = evidence()
    with pytest.raises(EarningsError):
        api.inspect(REPORT | {"event_text": "另一則公告"}, b)
    b.bills[0].rows[0].pop("B")
    with pytest.raises(EarningsError):
        api.inspect(REPORT, b)
    with pytest.raises(EarningsError):
        gen.search(b.fields, [])
    with pytest.raises(EarningsError):
        gen.search(b.fields, [([{"A": Fraction(1)}], Fraction(1))])


def test_inconsistent_reordered_duplicates_and_duplicate_ids():
    b = evidence()
    b.bills.append(b.bills[0].model_copy(deep=True))
    with pytest.raises(EarningsError, match="單號"):
        api.inspect(REPORT, b)
    b.bills[-1].id = "two"
    b.bills[-1].rows.reverse()
    b.bills[-1].rows[0]["B"] = "2.0"
    b.bills[-1].amount = "4"
    with pytest.raises(EarningsError, match="相同明細"):
        api.inspect(REPORT, b)


def test_stateless_api_no_adapter_and_no_writes(tmp_path):
    db = Store(tmp_path / "bills")
    rid = db.create(
        Event(
            event_text=EVENT,
            research_target=REPORT["target"],
            research_horizon=REPORT["horizon"],
            as_of="2026-01-01T00:00:00Z",
        ),
        Fixture(),
    )["report_id"]
    root = f"/reports/{rid}/revisions/1/forecast-translation/unified"
    model = Model()
    url = root + "/receipts/synthesize"
    with TestClient(create_app(db, model)) as client:
        before = client.get(root).json()
        payload = evidence().model_dump()
        assert client.post(url, json=payload).json() == api.inspect(REPORT, evidence())
        assert (
            client.post(url, json=payload | {"session": {"context": P}}).status_code
            == 422
        )
        assert client.post(url, json={"session": {"context": P}}).status_code == 422
        h = body(batches=[{"id": "t", "rows": payload["bills"][0]["rows"]}])
        question = client.post(root + "/receipts/plan", json=h.model_dump()).json()[
            "next"
        ]
        h.readings.append(
            api.live.Reading(key=question["key"], source="發票影本", amount="3")
        )
        result = client.post(url, json={"session": {"context": h.model_dump()}})
        assert result.status_code == 200 and result.json()["proposals"], result.text
        assert "發票影本" not in result.text
        h.readings[0].key = "0" * 64
        assert (
            client.post(url, json={"session": {"context": h.model_dump()}}).status_code
            == 422
        )
        assert client.get(root).json() == before and not model.calls


def test_independent_synthesis_cannot_resurrect_rejected_followup():
    b = api.repair.Request(context=P)
    q = api.repair.stress.inspect(REPORT, b)["next"]
    b.replies.append(api.live.Reading(key=q["key"], source="試算", amount="1"))
    r = api.repair.inspect(REPORT, b)
    b.followup = api.live.Reading(key=r["next"]["key"], source="複核", amount="1")
    result = api.inspect(REPORT, api.Recovery(session=b))
    assert all(x["amounts"] == ["1", "1"] for x in result["proposals"])
    assert not {x["formula"] for x in result["proposals"]} & {
        v["formula"] for v in r["suggestions"].values()
    }
    b.followup.key = "a" * 64
    with pytest.raises(EarningsError):
        api.inspect(REPORT, api.Recovery(session=b))


def test_joint_preserves_confirmed_totals_and_uses_new_grammar():
    q, c = trial.inputs()[9]
    t = trial.d.original.Trial(c, q)
    report, session = trial.setup(t, 1)
    query = api.probe.inspect(report, session)["next"]
    session.replies.append(
        api.live.Reading(key=query["key"], source="模擬", amount="64")
    )
    joint = api.probe.Joint(**session.model_dump(), design="joint")
    out = api.inspect(report, api.Recovery(session=joint))
    assert [x["origin"] for x in out["proposals"]] == ["local", "grammar"]
    assert out["proposals"][1]["formula"] == "SUM(((A+B)*MIN(C,D)))"
    assert all(x["amounts"] == ["64"] for x in out["proposals"])
    assert api.probe.inspect(report, session)["remaining"] == 0
    with pytest.raises(EarningsError):
        api.inspect(
            report, api.Recovery(session=api.repair.Request(**session.model_dump()))
        )
