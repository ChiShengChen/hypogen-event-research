"""Small public fixtures only. Network and issuer data are unnecessary."""

import json
from pathlib import Path

import pytest

from research.hypogen2.reasoning_r6 import blind, challenge, score
from research.hypogen2.reasoning_r6.pipeline import receipt
from research_app.mechanism_brief import brief, contextualize, direction, guidance_range
from research_app.mechanism_research import (
    audit_policy,
    collect,
    extract,
    fingerprint,
    intervention,
    route,
    value_of_evidence,
)

CIK = "0000000012"
CUTOFF = "2026-05-31"
START = "2026-04-01"
ACC = "0000000012-26-000009"


def synthetic(link):
    recent = {
        "form": ["10-Q", "8-K", "10-Q", "8-K", "8-K"],
        "items": ["", "2.02", "", "2.02", "5.02"],
        "accessionNumber": [ACC] * 5,
        "filingDate": [
            "2026-05-02",
            "2026-05-01",
            "2026-06-02",
            "2026-05-31",
            "2026-05-09",
        ],
        "acceptanceDateTime": [
            f"2026-{d}T01:00:00Z" for d in ("05-02", "05-01", "06-02", "06-01", "05-09")
        ],
        "primaryDocument": ["ok.htm", "ok.htm", "late.htm", "late.htm", "late.htm"],
    }

    def get(url):
        if url.endswith(".json"):
            return json.dumps({"cik": 12, "filings": {"recent": recent}}).encode()
        if url.endswith("-index.html"):
            return f'<table><tr><td>EX-99.1</td><td><a href="{link}">text</a></td></tr></table>'.encode()
        assert url.endswith(("/ok.htm", "/release.htm"))
        return b"<p>Net sales increased due to higher volumes and lower costs.</p>"

    return get


def test_sec_scope():
    url = "/Archives/edgar/data/12/000000001226000009/release.htm"
    docs, trace = collect(CIK, START, CUTOFF, synthetic(url), accession=ACC)
    assert [x["kind"] for x in docs] == ["report", "release"]
    assert len(trace) == 4 and docs[1]["url"].endswith(url)
    assert not collect(CIK, START, CUTOFF, lambda _: None)[0]
    for u in [
        url.replace("/12/", "/13/"),
        "https://invalid.example",
        url + "/../x.htm",
    ]:
        assert len(collect(CIK, START, CUTOFF, synthetic(u))[0]) == 1
    with pytest.raises(ValueError):
        collect("0000000001", START, CUTOFF, synthetic(url))
    with pytest.raises(ValueError):
        collect("../issuer", START, CUTOFF, synthetic(url))


def make_doc(text, kind="report"):
    pytest.importorskip("lxml")
    return {
        "issuer": CIK,
        "raw": text.encode(),
        "sha256": fingerprint(text.encode()),
        "filed": START,
        "kind": kind,
        "url": "https://example.invalid/",
    }


def test_cutoff_digest_and_hidden():
    doc = make_doc(
        '<div style="display: none">Sales fell due to lower prices in the period.</div><script>Sales grew due to volume.</script><p>Sales increased primarily due to higher unit volumes.</p><p>Sales could decline due to a fall in demand.</p>'
    )
    data = extract(doc, CUTOFF)
    assert [r["quote"] for r in data["attribution"]] == [
        "Sales increased primarily due to higher unit volumes."
    ]
    assert data["caution"] and not data["guidance"]
    with pytest.raises(ValueError):
        extract(doc, "2026-03-31")
    with pytest.raises(ValueError):
        extract(dict(doc, raw=b"changed"), CUTOFF)


def test_competing_evidence():
    a = make_doc(
        "<p>Sales increased primarily due to higher volumes.</p><p>Segment sales declined due to lower volumes and increased costs.</p>"
    )
    g = make_doc(
        "<p>Q2 2026 Outlook</p><p>We expect revenue of $82 million to $86 million.</p>",
        "release",
    )
    sources = {d["kind"]: dict(meta=d, **extract(d, CUTOFF)) for d in (a, g)}
    z = brief({"sources": sources}, None, 2)
    t = next(t for t in z["tests"] if t["channel"] == "units")
    assert t["scope_check"] and t["direction"] is None
    assert z["guidance"]["range_usd_millions"] == [82, 86]
    assert z["causal_status"] == "unresolved"
    assert contextualize(z, {"fuel": {}})["events"] == []
    assert direction("not due to higher costs", "cost") is None
    assert direction("unfavorable impact of currency", "fx") == "down"


@pytest.mark.parametrize(
    "s",
    [
        "Full-year revenue $1 million to $4 million",
        "Q2 subscriptions revenue $1 million to $4 million",
        "Q2 constant currency sales $1 million to $4 million",
        "Q3 revenue $1 million to $4 million",
        "Q2 revenue $4 million to $1 million",
        "Q2 revenue $1 to $4 billion",
    ],
)
def test_scope_guards(s):
    assert guidance_range(s, 2) is None


@pytest.mark.parametrize(
    "a,b,action",
    [(0.19, 0.25, "R5"), (0.2, 0.19, "R4"), (0.2, 0.2, "defer"), (0.85, 0.7, "defer")],
)
def test_routing(a, b, action):
    r = route(
        {
            "selected": "a",
            "menu": {"picks": {"error": "b"}},
            "decision": {"scores": {"a": {"tail": a}, "b": {"tail": b}}},
        }
    )
    assert r["action"] == action
    assert (r["pick"] is None) == (action == "defer")
    assert r["shadow"] == ("a" if action == "R5" else "b")
    assert route(None)["shadow"] is None


def test_counterfactual():
    for i in range(5):
        s = {
            "B": 12,
            "x": [-8, 20],
            "y": [-4, 8],
            "beta": i / 2,
            "keep": 0.25,
            "fee": 3,
        }
        assert intervention(12, s["x"], s["y"], s["beta"], 0.25, 3)[
            "after"
        ] == blind.oracle(s)
    with pytest.raises(ValueError):
        intervention(1, [2, 1], [1, 2], 1, 0, 0)


def test_optimal_query_and_branch_review():
    tests = {"a": {"cost": 0.01, "prob": [1, 0]}, "b": {"cost": 0, "prob": [0.5, 0.5]}}
    p = value_of_evidence([2, 2], [1, -2], tests)
    assert (
        p["stop"]["action"] == "D" and p["query"] == "a" and p["expected_loss"] == 0.01
    )
    assert audit_policy(p, "a", "P", "N")["consistent"]
    assert audit_policy(p, "a", "P", "P")["review"] == ["no"]
    tests["a"]["cost"] = 0.25
    assert value_of_evidence([2, 2], [1, -2], tests)["query"] is None
    for weights in ([0, 0], [1, -1], [1, float("nan")]):
        with pytest.raises(ValueError):
            value_of_evidence(weights, [1, -1], tests)
    for i in range(1, 40):
        _, _, _, best, risks = challenge.sample(i)
        assert min(risks, key=risks.get) == best and len(risks) == 30


def test_scoring_and_receipt(tmp_path: Path):
    assert score.objective(["S", 2, -1, 4], ["S", 1, -1, 4], [1, 2]) == [1, 1, 1, 1]
    assert score.objective(["X", 2, -1, 4], ["S", 1, -1, 4], [1]) == [0, 0, 1, 0]
    assert score.objective(None, [], []) == [0] * 4
    assert not blind.valid(["X", "U", True, 0, 1, "ex", "q"])
    (tmp_path / "data").write_bytes(b"first")
    receipt(tmp_path, "lock", ["data"], False)
    (tmp_path / "data").write_bytes(b"second")
    with pytest.raises(ValueError):
        receipt(tmp_path, "lock", ["data"], True)


def test_excerpt_recovery():
    from research_app.mechanism_brief import expand_context

    raw = make_doc(
        "<p>Service revenue.</p><p>This increase was primarily driven by higher volumes and pricing on sales.</p>"
    )
    d = brief({"sources": {"report": {"meta": raw, **extract(raw, CUTOFF)}}}, None, 2)
    with pytest.raises(ValueError):
        expand_context(d, lambda _: b"substitute")
    quote = expand_context(d, lambda _: raw["raw"])["quotes"]["report/attribution/0"]
    assert quote["context"]["blocks"][0] == "Service revenue."
