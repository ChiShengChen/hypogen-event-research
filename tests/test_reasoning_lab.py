import json
from datetime import UTC, date
from hashlib import sha256
from pathlib import Path

import pytest

from research.hypogen2.reasoning import blind, lab, outlooks, policy
from research_app.filing_search import search
from research_app.reasoning_lab import (
    band,
    check,
    enumerate_worlds,
    investigate,
    reason,
)

ROOT = Path(blind.__file__).parent / "demo"


@pytest.fixture
def packet():
    return json.loads((ROOT / "case.json").read_text())


def test_mechanisms_and_falsifier(packet):
    x = packet["levels"]
    w = reason(x)
    assert len(list(enumerate_worlds(x))) == 48
    rival = w["counterexample"]
    a, b = map(check, (w["forecast"], rival["alternative"]))
    assert a["O"] != b["O"]
    k = rival["field"]
    assert rival["midpoint"] == pytest.approx((a[k] + b[k]) / 2)
    assert a["R"] - a["C"] - rival["break_even_E"] == pytest.approx(x["anchor"]["O"])
    assert all(sum(q["partitions"].values()) == 48 for q in w["options"])


def test_voi_is_expected_loss_reduction(packet):
    x = packet["levels"]
    r = reason(x)
    for option in r["options"]:
        expected = (
            sum(
                n * reason(x, observed={option["field"]: v})["risk_pct"]
                for v, n in option["partitions"].items()
                if n
            )
            / r["support"]
        )
        assert option["gain"] == pytest.approx(r["risk_pct"] - expected)
    assert r["next"]["net"] == max(q["net"] for q in r["options"])
    assert reason(x, costs=dict.fromkeys("RCE", 1e3))["next"] is None


def test_charged_miss_and_replanning(packet):
    x = packet["levels"]
    r = investigate(x, lambda k: None, 2)
    assert r["spent"] == len({q["field"] for q in r["trace"]}) == 2
    assert r["support"] == 48
    run = investigate(x, lambda k: band(x["last"][k], x["anchor"][k], 1.04), 2)
    first = run["trace"][0]
    after = reason(x, observed={first["field"]: first["reply"]})
    if run["spent"] == 2:
        assert run["trace"][1]["field"] == after["next"]["field"]
    assert investigate(x, lambda k: 1 / 0, 0)["spent"] == 0


def test_off_grid_and_no_identification(packet):
    x = dict.fromkeys(("p", "last", "anchor", "prior"), packet["levels"]["p"])
    assert reason(x)["counterexample"] is None
    assert reason(x)["unique_levels"] == 1
    assert reason(x)["next"] is None
    assert reason(x, observed={"C": "above"})["forecast"] is None


@pytest.mark.parametrize("bad", [0, -1, True, float("nan"), float("inf"), "1", 123])
def test_bad_financials(packet, bad):
    packet["levels"]["last"]["R"] = bad
    with pytest.raises(ValueError):
        reason(packet["levels"])


@pytest.mark.parametrize(
    "kwargs", [{"costs": {"C": -1}}, {"observed": {"R": "up"}}, {"available": ["X"]}]
)
def test_invalid_options(packet, kwargs):
    with pytest.raises(ValueError):
        reason(packet["levels"], **kwargs)


def test_branch_is_conditional_only(packet):
    r = lab.run(packet, ROOT)
    assert r["filing_search"]["status"] == "verified"
    assert r["unconditional"] == reason(packet["levels"])
    assert r["condition"] == "if_revenue_guidance_holds"
    assert r["conditional"]["support"] < 48
    assert r["filing_search"]["proof"]["citations"]
    packet["unit"] = "NTD"
    with pytest.raises(ValueError):
        lab.run(packet, ROOT)


def test_straddle_no_false_update(packet, tmp_path):
    raw = (ROOT / "release.html").read_bytes().replace(b"114 million", b"112 million")
    (tmp_path / "release.html").write_bytes(raw)
    packet["filing"]["documents"][0]["sha256"] = sha256(raw).hexdigest()
    result = lab.run(packet, tmp_path)
    assert result["conditional"] is None and result["condition"] == "straddles_boundary"


def test_path_outside_catalog(packet):
    with pytest.raises(ValueError):
        lab.local_fetch(ROOT, {"file": "../lab.py"})


@pytest.mark.parametrize(
    "patch",
    [
        {"ticker": "OTHER"},
        {"obtained_at": "2026-01-11T00:00:00Z"},
        {"source_url": "http://example.org"},
        {"published_at": "2026-01-01T00:00:00Z"},
    ],
)
def test_no_access_before_verification(packet, patch):
    c = packet["filing"]
    c["documents"][0].update(patch)
    r = search(c, lambda _: 1 / 0)
    assert r["usage"]["reads"] == 0 and r["proof"] is None


def test_budget_hash_duplicate_conflict(packet):
    c = packet["filing"]
    first = c["documents"][0]
    source = (ROOT / "release.html").read_bytes()
    assert search(c, lambda _: 1 / 0, reads=0)["status"] == "incomplete"
    assert search(c, lambda _: source, checks=0)["status"] == "incomplete"
    assert search(c, lambda _: source + b".")["status"] == "incomplete"
    c["documents"].append(dict(first, id="duplicate"))
    assert search(c, lambda _: source)["usage"]["reads"] == 1
    second = source.replace(b"115 million", b"120 million")
    c["documents"].append(dict(first, id="second", sha256=sha256(second).hexdigest()))

    def fetch(m):
        return second if m["id"] == "second" else source

    assert search(c, fetch)["status"] == "conflict"
    assert search(c, fetch, reads=1)["proof"] is None


@pytest.mark.parametrize(
    "old,new",
    [
        ("first quarter", "second quarter"),
        ("expects", "does not expect"),
        ("Total revenue", "Product revenue"),
        ("Total revenue", "Adjusted revenue"),
        ("of $", "of at least $"),
        ("of $", "of CAD $"),
        ("115 million", "115 billion excluding acquisitions"),
        ("of $114 million to $115 million", "up 15%"),
    ],
)
def test_scope_rejections(packet, old, new):
    source = (ROOT / "release.html").read_text().replace(old, new).encode()
    c = packet["filing"]
    c["documents"][0]["sha256"] = sha256(source).hexdigest()
    assert search(c, lambda _: source)["proof"] is None


def test_span_proof_excludes_next_column(packet):
    c = packet["filing"]
    c["fiscal_label"] = "Three Months Ended March 31, 2026"
    text = """<p>Financial guidance</p><table><tr><td>(in millions)</td>
    <td colspan='3'>Three Months Ended March 31, 2026</td><td>Full Year 2026</td></tr>
    <tr><td>Revenue [1]</td><td>$101</td><td>to</td><td>$120</td><td>$510</td></tr></table>"""

    def query(source):
        c["documents"][0]["sha256"] = sha256(source).hexdigest()
        return search(c, lambda _: source)["proof"]

    proof = query(text.encode())
    assert (proof["new_low"], proof["new_high"]) == ("101000000", "120000000")
    assert query(text.replace("in millions", "unspecified").encode()) is None
    assert query(text.replace("Revenue [1]", "Segment revenue").encode()) is None


@pytest.mark.parametrize(
    "text,expected",
    [
        ("approximately 30%", "approximate"),
        ("will be higher than 25%", "one_sided"),
        ("Mid-30% range", "qualitative_band"),
        ("approximately Q2 gross margin subject to FX effect", "conditional_relative"),
        ("not approximately 30%", None),
        ("was 27.5%", None),
    ],
)
def test_qualitative_not_hard(text, expected):
    assert outlooks.classify(text) == expected


def test_qualitative_scope():
    s = "www.umc.com 2025/07/01 Third Quarter 2025 Outlook & Guidance ‧Wafer Shipments: flat ‧ASP in USD: remain firm ‧Gross Profit Margin: Approximately 30% ‧Capacity Utilization: 70%"
    args = (
        "2025Q3",
        date(2025, 7, 1),
        "https://www.sec.gov/Archives/edgar/data/1033767/000000000000000001/umc-ex99.htm",
    )
    r = outlooks.qualitative(s, *args)
    assert r["hard_band"] is None and s[slice(*r["span"])] == r["quote"]
    assert outlooks.qualitative(s + s, *args) is None
    assert outlooks.qualitative(s.replace("Third", "First"), *args) is None
    assert (
        outlooks.qualitative(s, *args[:2], args[2].replace("gov/", "gov.example/"))
        is None
    )


def test_release_gating():
    def row(i, gain):
        return {
            "code": "X",
            "target": str(i),
            "cutoff": f"2025-0{i}-10",
            "released": "2025-04-10",
            "original_guide": False,
            "log": [{"lane": "search", "status": "used"}],
            "actual": 2,
            "calls": {"B": {"eps": 1}, "C": {"eps": 1 + gain}},
        }

    rows = [row(i, 1) for i in range(1, 4)]
    assert [r["action"] for r in policy.panel_replay(rows)] == [True, True, False]
    rows[0]["released"] = "2025-03-10"
    assert not policy.panel_replay(rows)[-1]["action"]
    rows[0]["released"] = "2025-03-09"
    assert policy.panel_replay(rows)[-1]["action"]
    rows[-1]["calls"]["C"]["eps"] = 999
    assert policy.panel_replay(rows)[-1]["action"]
    with pytest.raises(ValueError):
        policy.panel_replay(rows + rows)


def test_sign_test():
    assert blind.comparison([0] * 16)["p_two_sided"] == 1
    assert blind.comparison([1, 1, 1, 0])["p_two_sided"] == 0.25
    assert not blind.valid(None)
    assert not blind.valid(
        {"R": 1, "C": 1, "E": 1, "O": -1, "mechanism": "a" * 66, "falsifier": "test"}
    )


def _discover(packet, *, url=None, cik=7, as_of=None, duplicate=False):
    from datetime import datetime

    from research_app.filing_discovery import discover

    case = dict(packet["filing"], cik=cik, filing_date="2026-01-10")
    case.pop("as_of")
    if as_of:
        case["as_of"] = as_of
    path = "/Archives/edgar/data/7/000000000726000012/"
    href = url or path + "release.htm"
    extra = f'<a href="{path}repeat.htm">copy</a>' if duplicate else ""
    index = f'<table><tr><td><a href="{href}">release</a>{extra}</td><td>EX-99.1</td></tr></table>'
    feed = {
        "cik": "0000000007",
        "tickers": ["DEMO"],
        "filings": {
            "recent": {
                "form": ["8-K"],
                "items": ["2.02,9.01"],
                "accessionNumber": ["0000000007-26-000012"],
                "acceptanceDateTime": ["2026-01-10T10:00:00Z"],
                "filingDate": ["2026-01-10"],
            }
        },
    }

    def fetch(key):
        if key.startswith("https://data.sec.gov/submissions/CIK"):
            return json.dumps(feed).encode()
        if key.endswith("-index.html"):
            return index.encode()
        assert key == "https://www.sec.gov" + path + "release.htm"
        return (ROOT / "release.html").read_bytes()

    return discover(case, fetch, now=lambda: datetime(2026, 1, 11, tzinfo=UTC))


def test_sec_discovers_without_given_url(packet):
    result = _discover(packet)
    assert result["status"] == "verified" and len(result["requests"]) == 3
    assert result["proof"]["source_sha256"] == result["requests"][-1]["sha256"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"url": "https://example.org/foreign.htm"},
        {"url": "/Archives/edgar/data/8/000000000726000012/a.htm"},
        {"cik": 8},
        {"duplicate": True},
        {"as_of": "2026-01-10T11:00:00Z"},
    ],
)
def test_sec_rejects_ambiguous_sources_and_late_capture(packet, kwargs):
    result = _discover(packet, **kwargs)
    assert result["status"] == "unavailable" and result["proof"] is None


def test_blind_map_integrity(tmp_path, monkeypatch):
    from research.hypogen2.reasoning.blind import inputs, mask, read, save, score

    tokens = pytest.importorskip("tiktoken")
    monkeypatch.setattr(tokens, "get_encoding", lambda _: None)
    inputs(tmp_path)
    for i in range(4):
        save(tmp_path / f"out{i + 1}.json", {})
    mask(tmp_path)
    keys = read(tmp_path / "key1.json")
    keys["S01"] = {"A": "archive"}
    save(tmp_path / "key1.json", keys)
    with pytest.raises(ValueError, match="packet"):
        score(tmp_path)
