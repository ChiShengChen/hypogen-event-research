"""Synthetic disclosure text, public historical input packets and no network."""

import json
from datetime import date
from pathlib import Path

import pytest

from research.hypogen2.analyst_v2.panel import Panel
from research.hypogen2.evidence_replay import extract as ext
from research.hypogen2.evidence_replay import predict as pred
from research.hypogen2.evidence_replay import score
from research_app.analyst_numbers import Guidance

URL = "https://www.sec.gov/Archives/edgar/data/1046179/000000000000000000/test.htm"
SLIDE = "https://www.mediatek.com/fixtures/Presentation.pdf"
DAY = date(2024, 7, 18)
SEC = (
    "TSMC Reports Second Quarter EPS of NT$0.01 Test Jul. 18, 2024 -- TSMC (TWSE: 2330, demo) "
    "management expects the overall performance for third quarter 2024 to be as follows: "
    "Gross profit margin is expected to be between 30% and 34%; "
    "Operating profit margin is expected to be between 13% and 19%."
)
DECK = (
    "MediaTek 2024-Q4 Investor Conference February 7, 2025\f"
    "Business Outlook For 2025-Q1, we currently expect: Consolidated gross margin: 24% ± 2% "
    "Consolidated operating expense ratio: 14% ± 1%"
)


def fake():
    return {
        "code": "2330",
        "target": "2024Q3",
        "source": URL,
        "published": DAY.isoformat(),
        "retrieved": "2026-12-20T08:00:00+08:00",
        "lane": "search",
        "chars": len(SEC),
        "sha256": "f" * 64,
        "text_hash": "f" * 64,
        "band": ext.extract("2330", "2024Q3", DAY, URL, SEC).model_dump(mode="json"),
    }


def test_preserves_bounds_and_rates():
    b = fake()["band"]
    assert (
        b["gross_pct"] == [30, 34]
        and b["operating_pct"] == [13, 19]
        and b["cost_pct"] is None
    )
    m = ext.extract("2454", "2025Q1", date(2025, 2, 7), SLIDE, DECK)
    assert (
        m.gross_pct == (22, 26) and m.cost_pct == (13, 15) and m.operating_pct is None
    )
    assert len(ext.challenge("2330", "2024Q3", DAY, URL, SEC)) == 5


@pytest.mark.parametrize(
    "a,b",
    [
        ("30%", "38%"),
        ("30%", "-30%"),
        ("and 34%", "and 34 percentage points"),
        ("third", "second"),
        ("2330", "9999"),
        ("Jul.", "Oct."),
        ("between 30", "not between 30"),
    ],
)
def test_invalid_source(a, b):
    with pytest.raises(ValueError):
        ext.extract("2330", "2024Q3", DAY, URL, SEC.replace(a, b))


@pytest.mark.parametrize(
    "text",
    [
        DECK + DECK,
        DECK.replace("24% ± 2%", "about 24%"),
        DECK.replace("2025-Q1", "2024-Q1"),
        DECK.replace("2024-Q4", "2024-Q3"),
        DECK.replace("expense ratio", "income"),
    ],
)
def test_invalid_slides(text):
    with pytest.raises(ValueError):
        ext.extract("2454", "2025Q1", date(2025, 2, 7), SLIDE, text)


@pytest.mark.parametrize(
    "change",
    [
        {"code": "2408"},
        {"target": "2026Q3"},
        {"retrieved": "2024-08-01T00:00:00+08:00"},
        {"retrieved": "2025-01-01"},
        {"published": "2024-09-23"},
        {"sha256": "broken"},
        {"lane": "attached"},
        {"source": "https://example.org/disclosure"},
        {"chars": 0},
    ],
)
def test_metadata(change):
    with pytest.raises(ValueError):
        pred.check(fake() | change, Panel().packet("2330", "2024Q3", 2))


def test_missing_unreadable_and_valid_costs():
    p = Panel().packet("2330", "2024Q3", 2)
    original = p.model_dump_json()
    attached = fake() | {
        "lane": "attached",
        "source": p.quarters[-1].source,
        "chars": 0,
        "band": None,
    }
    a = pred.replay(p, [attached])
    b = pred.replay(p, [fake()])
    assert p.model_dump_json() == original
    assert (
        a["calls"]["A"] == a["calls"]["C"] == b["calls"]["strict_C"] == b["calls"]["B"]
    )
    assert b["calls"]["C"]["gross"] == 32
    assert b["calls"]["C"]["sales"] == a["calls"]["A"]["sales"]
    assert [r["status"] for r in a["log"]] == ["no_text", "miss"]
    costs = score.costs([r | {"actual": 0} for r in [a, b]])
    assert costs["B"]["reads"] == 1
    assert costs["C"]["units"] == 4
    assert costs["C_increment"]["queries"] == 2
    assert costs["C_increment"]["reads"] == 1
    with pytest.raises(ValueError):
        pred.replay(p, [fake(), fake()])


def test_existing_guide_and_hash_checks():
    p = Panel().packet("2330", "2025Q3", 2)
    assert pred.replay(p, [])["log"] == []
    with pytest.raises(ValueError):
        pred.with_guide(
            pred.core.AnalystRequest(packet=p), Guidance.model_validate(fake()["band"])
        )
    with pytest.raises(ValueError, match="receipt"):
        score.score({"receipts_hash": "broken"}, [])
    with pytest.raises(ValueError, match="panel"):
        score.score({"receipts_hash": pred.digest([]), "rows": []}, [])


def test_aggregate_arithmetic():
    folder = Path(ext.__file__).parent
    d = json.loads((folder / "summary.json").read_text())
    for key, pair in d["all"]["pairs"].items():
        right, left = key.split("-")
        assert pair["better"] + pair["worse"] + pair["tied"] == d["all"]["n"]
        assert d["all"]["eps_mae"][right] - d["all"]["eps_mae"][left] == pytest.approx(
            pair["delta"], abs=2e-8
        )
    assert (
        d["costs"]["C"]["units"]
        == d["costs"]["C_increment"]["units"] + d["costs"]["B"]["units"]
    )
    assert sum(row["n"] for row in d["by_issuer"].values()) == d["all"]["n"]
