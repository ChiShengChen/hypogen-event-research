"""R7 tests use only synthetic cases. No company archive or network required."""

from copy import deepcopy
from math import isclose
from pathlib import Path

import pytest

from research.hypogen2.reasoning_r2.packets import count
from research.hypogen2.reasoning_r2.sources import put
from research.hypogen2.reasoning_r7.__main__ import demo
from research.hypogen2.reasoning_r7.blind import equal, valid
from research.hypogen2.reasoning_r7.diagnostics import dependence
from research.hypogen2.reasoning_r7.judging import collect
from research.hypogen2.reasoning_r7.score import forecasts
from research_app.causal_research import CausalGraph, Shock, bridge
from research_app.mechanism_research import fingerprint
from research_app.research_archive import Reader, passages
from research_app.research_loop import (
    Finding,
    Idea,
    investigate,
    scope_limit,
    signals,
    split_cause,
    transitions,
    update,
)


def item(text, **kwargs):
    return {
        **demo()["passages"][0],
        "quote": text,
        "id": fingerprint(text.encode()),
        **kwargs,
    }


def test_accounting_equivalence_and_interaction():
    h = demo()["history"]
    a, b = [h[k]["level"] for k in ("2025Q1", "2026Q1")]
    g = CausalGraph(
        a,
        b,
        {
            "price": Shock(sales_ratio=1.05),
            "volume": Shock(sales_ratio=1.2),
            "procurement": Shock(margin_delta=0.02),
        },
    )
    assert isclose(sum(bridge(a, b)["terms"].values()), 10)
    assert all(isclose(g.do()[k], b[k]) for k in "RCEO")
    assert isclose(g.do("price")["R"], 120)
    assert isclose(g.do("price", "volume")["R"], 100)
    assert isclose(g.interaction("price", "procurement"), 0.12)
    assert g.do()["R"] == CausalGraph(a, b, {}).do()["R"]
    assert g.export()["identified"] is False
    with pytest.raises(ValueError):
        g.do("mystery")
    with pytest.raises(ValueError):
        g.interaction("price", "price")
    with pytest.raises(ValueError):
        CausalGraph(a, b, {"R": Shock()})
    with pytest.raises(ValueError):
        Shock(sales_ratio=-1)


def test_correlated_and_independent_evidence():
    a = Finding("rain", "A", "one", "up")
    b = Finding("rain", "A", "two", "up")
    c = Finding("rain", "B", "three", "up")
    assert update(0.5, "up", [a]) == update(0.5, "up", [a, b, a])
    assert isclose(update(0.5, "up", [a, b, c])["score"], 0.9)
    x = Finding("rain", "A", "four", "down")
    conflict = update(0.5, "up", [a, x])
    assert conflict["status"] == "conflict" and conflict["score"] == 0.5
    assert update(0.5, "up", [x, a]) == conflict
    with pytest.raises(ValueError):
        update(0.5, "up", [a, Finding("rain", "A", "one", "down")])
    with pytest.raises(ValueError):
        update(0.5, "up", [a, Finding("snow", "A", "two", "up")])
    with pytest.raises(ValueError):
        Finding("a", "b", "c", "down", float("nan"))
    with pytest.raises(ValueError):
        transitions({"x": {}}, {"x": {"status": "supported", "score": 0.1}})
    check = dependence()
    assert check["patterns"] == 8 and check["max_posterior_error"] == 0
    assert check["brier"]["grouped"] < check["brier"]["count_all"]


@pytest.mark.parametrize("phrase", ["led to", "contributed to", "resulted in"])
def test_direction(phrase):
    assert split_cause(f"Higher volumes {phrase} revenue growth") == (
        "revenue growth",
        "Higher volumes",
    )
    assert split_cause("Revenue grew due to higher prices") == (
        "Revenue grew",
        "higher prices",
    )
    assert split_cause("Revenue growth was not due to prices") is None
    assert signals("lower sales volumes but higher prices") == {
        "units": "down",
        "price": "up",
    }


def test_answer_retraction_and_regeneration():
    case = demo()
    first = item(
        "Sales declined due to lower volumes and a decrease in camera units shipped."
    )
    second = item(
        "Sales growth was primarily due to higher volumes in the three months."
    )
    seq = iter([first, second])
    r = investigate(case, budget=2, ask=lambda _: next(seq))
    s = r["steps"][0]
    assert s["changes"]["units|up|sales"]["action"] == "withdraw"
    assert "units|down|sales" in s["new"]
    assert "camera units shipped|down|sales" in s["new"]
    assert r["hypotheses"]["units|up|sales"]["status"] == "conflict"
    assert r["hypotheses"]["units|down|sales"]["review"]
    assert len(r["steps"]) == 2
    assert r["causal_status"] == "unidentified"


def test_unrestricted_proposition_and_no_future_text():
    snapshots = []

    def propose(b, seen):
        snapshots.append(seen)
        b.clear()
        return [
            Idea(
                "license renewal",
                "down",
                "sales",
                "contract churn",
                "renewals growing refutes contraction",
            )
        ]

    r = investigate(demo(), propose=propose)
    assert snapshots[0] == [] and len(snapshots) == 4
    assert snapshots[1] == [r["steps"][0]["evidence"]["quote"]]
    assert "license renewal|down|sales" in r["hypotheses"]
    assert r["graph"]["bridge"]["operating_change"] == 10


def test_real_budget_and_no_repeated_queries():
    for budget in range(5):
        r = investigate(demo(), budget=budget)
        qs = [z["choice"]["question"] for z in r["steps"]]
        assert len(qs) == len(set(qs)) <= budget
    assert not investigate(demo(), cost=1)["steps"]
    assert investigate(demo(), ask=lambda _: None)["stop"] == "source exhausted"
    assert (
        investigate(demo(), ask=lambda _: demo()["passages"][0])["stop"]
        == "duplicate response"
    )
    with pytest.raises(ValueError):
        investigate(demo(), budget=True)
    with pytest.raises(ValueError):
        investigate(demo(), cost=float("nan"))


@pytest.mark.parametrize(
    "patch",
    [
        {"filed": "2026-06-01"},
        {"period": "2025-03-31"},
        {"id": "bad"},
        {"issuer": "other"},
    ],
)
def test_archive_integrity(patch):
    case = demo()
    case["passages"][-1].update(patch)
    with pytest.raises(ValueError):
        investigate(case)
    with pytest.raises(ValueError):
        investigate(demo(), ask=lambda _: case["passages"][-1])


@pytest.mark.parametrize(
    "text",
    [
        "Other expense decreased primarily due to lower interest expense.",
        "Interest income increased because of higher rates.",
        "Higher sales in the organic segment reflected higher prices.",
        "Operating expenses could decline because of lower marketing costs.",
        "Sales for the first quarter of 2025 were driven by higher volumes.",
    ],
)
def test_unusable_evidence(text):
    rec = item(text)
    assert scope_limit(rec)
    assert investigate(demo(), ask=lambda _: rec, budget=1)["disposition"] == "defer"


def test_exact_quote_and_dedup():
    pytest.importorskip("lxml")
    text = "Gross margin increased due to lower import costs and higher manufacturing throughput in the latest quarter."
    raw = ("<div><p>" + text + "</p><p>" + text + "</p></div>").encode()
    doc = {
        "raw": raw,
        "sha256": fingerprint(raw),
        "issuer": "A",
        "filed": "2026-04-30",
        "kind": "report",
        "url": "example",
        "accession": "a",
    }
    results = passages([doc], "A", "2026-05-31")
    assert len(results) == 1 and results[0]["quote"] == text
    reader = Reader(results)
    assert reader.ask("import costs")["matched"] and reader.ask("second") is None
    with pytest.raises(ValueError):
        passages([doc], "B", "2026-05-31")


def test_budgets_and_invalid_votes(tmp_path: Path):
    pytest.importorskip("tiktoken")
    x, y = equal('{"id":"A"}', '{"id":"A","note":"different amount"}')
    assert count(x) == count(y)
    assert valid(["1", "mech", "rival", "revision", "test", 3], 2)
    for bad in (True, -101, float("inf")):
        assert not valid(["1", "m", "a", "b", "c", bad], 2)
    assert not valid(["2", "keep", "text", "q" * 156], 1)
    put(tmp_path / "votes0.json", {"i": [[1] * 6, [True] * 6]})
    with pytest.raises(ValueError):
        collect(tmp_path, "votes", {}, lambda _: {"i": ("i", ["direct", "assisted"])})


def test_missing_targets_are_not_zero_losses():
    case = deepcopy(demo())
    case["history"]["2025Q2"] = case["history"]["2025Q1"]
    x = forecasts(case, None, {"direct": {"forecast": 3}, "assisted": None})
    assert all(v is None for v in x["loss"].values())
    y = forecasts(
        case, {"level": {"R": 110}}, {"direct": {"forecast": 3}, "assisted": None}
    )
    assert isclose(y["loss"]["direct"], 7)
    assert y["direction"]["direct"] == 1 and y["direction"]["assisted"] is None


def test_specific_noun_and_ambiguous_pronoun():
    from research_app.research_loop import new_terms

    text = "Operating expenses increased due to higher payroll costs and increased our efforts in sales."
    assert [a.driver for a in new_terms(item(text))] == ["payroll costs"]


def test_separate_document_does_not_influence_selection():
    from research.hypogen2.reasoning_r7.diagnostics import cross_document

    case = demo()
    for r in case["passages"]:
        r["kind"] = "report"
    c = deepcopy(case)
    assert cross_document([c])[0]["n"] == 0
    duplicate = dict(case["passages"][0], kind="release")
    first = cross_document([{**c, "passages": [*c["passages"], duplicate]}])[1][0]
    assert not first["release_ids"]
    other = item(
        "Gross margin expanded while sales grew because of higher prices.",
        kind="release",
    )
    second = cross_document([{**c, "passages": [*c["passages"], other]}])[1][0]
    assert first["adaptive"]["lead"] == second["adaptive"]["lead"]
    assert second["adaptive"]["status"] == "supported"
