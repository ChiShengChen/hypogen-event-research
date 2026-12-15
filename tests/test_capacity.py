"""Deterministic flow bounds and evidence limits for V20."""

from copy import deepcopy
from itertools import product

import pytest

from research_app.auto_intake import AutoInput, to_event
from research_app.capacity import analyze
from research_app.research import build_context

MONTH = "本月訂單需求 120 件，組裝產能 100 件，測試產能 80 件。"
EN = "Monthly demand 120 units, assembly capacity 100 units, test capacity 80 units."


def test_raw_intake_and_parallel_interpretations():
    report = build_context(to_event(AutoInput(text=MONTH)))
    original = deepcopy(report)
    (row,) = analyze(report)
    assert report == original
    assert row["period"] == "本月" and row["unit"] == "件"
    assert row["stages"] == [
        {"name": "需求", "value": 120},
        {"name": "組裝", "value": 100},
        {"name": "測試", "value": 80},
    ]
    assert row["binding"] == ["測試"] and row["next_binding"] == ["組裝"]
    assert row["throughput"] == 80 and row["unmet"] == 40 and row["unlock"] == 20
    assert not row["evidence_ids"] and "待核" in row["assumption"]
    assert "上限" in row["formula"] and "不代表實際交付或獲利" in row["assumption"]
    (english,) = analyze({"event_text": EN})
    assert english["binding"] == ["test"] and english["next_binding"] == ["assembly"]
    assert english["period"] == "monthly" and english["unit"] == "units"
    assert english["unlock"] == row["unlock"]


def test_conservation_and_exact_one_gate_counterfactual():
    # Independently enumerate all feasible production volumes, and then relax
    # each station separately. Includes ties, shutdown and zero-demand cases.
    for d, a, b, c in product(range(5), repeat=4):
        text = f"本季需求{d}件，組裝產能{a}件，測試產能{b}件，出貨上限{c}件。"
        (row,) = analyze({"event_text": text})
        limits = [a, b, c]
        q = max(x for x in range(d + 1) if all(x <= cap for cap in limits))
        best = max(x for x in range(d + 1) if sum(x > cap for cap in limits) <= 1)
        assert (row["throughput"], row["unmet"], row["unlock"]) == (q, d - q, best - q)
        assert row["binding"] == [s["name"] for s in row["stages"] if s["value"] == q]
        if q == d or len(row["binding"]) > 1:
            assert row["unlock"] == 0 and not row["next_binding"]
        else:
            assert row["next_binding"] == [s["name"] for s in row["stages"] if s["value"] == best]


def test_one_station_and_grouped_integers():
    (row,) = analyze({"event_text": "每週訂單量 1,200 台，測試產能為 ８００ 台。"})
    assert row["unlock"] == 400 and row["next_binding"] == ["需求"]
    (tied,) = analyze(
        {"event_text": "Monthly demand 10 units, test capacity 10 units, shipping capacity 10 units."}
    )
    assert tied["unlock"] == 0 and tied["binding"] == ["需求", "test", "shipping"]


@pytest.mark.parametrize(
    "text",
    [
        "需求 120 件，組裝產能 70 件。",
        "本月需求 120 件，下月組裝產能 80 件。",
        "本月訂單需求 120 件。組裝產能 80 件。",
        "本月需求 120 件，甲廠組裝產能 100 件，乙廠測試產能 80 件。",
        "本月需求 120 件，組裝產能 100 件，測試產能 80 批。",
        "本月需求 120 件，組裝產能 100 件，組裝產能 80 件。",
        "本月需求 120 件，組裝產能 100 至 150 件。",
        "本月需求 120 件，組裝產能 -1 件。",
        "本月需求 120 件，組裝產能 0.8 件。",
        "本月需求 120 件，測試產能 80 件但另有外包。",
        "預估" + MONTH,
        "預估如下：\n" + MONTH,
        "並非" + MONTH,
        "Monthly demand 120 units, test capacity 80 units, assembly capacity 70 units or higher.",
        "Monthly demand 10 units, test capacity 1,00 units.",
        "Monthly demand 120 units, test capacity 80 units, testing capacity 60 units.",
        "Not " + EN,
        "Forecast:\n" + EN,
        "Monthly demand 120 units, estimated assembly capacity 80 units.",
        "Monthly demand 120 units, assembly capacity 80 lots.",
    ],
)
def test_ambiguous_values_do_not_imply_a_bottleneck(text):
    assert not analyze({"event_text": text})


def test_disclosure_visibility_and_no_cross_source_composition():
    row = dict(
        id="a:1",
        synthetic=False,
        kind="disclosure",
        quote=EN,
        published_at="2025-12-31T15:00:00Z",
        obtained_at="2025-12-31T16:00:00Z",
    )
    report = dict(as_of="2026-01-01T00:00:00+08:00", event_text=MONTH, evidence=[row])
    (parsed,) = analyze(report)
    assert parsed["evidence_ids"] == ["a:1"] and parsed["binding"] == ["test"]
    for patch in (
        dict(kind="scenario"),
        dict(kind="unspecified"),
        dict(synthetic=True),
        dict(obtained_at="2025-12-31T16:00:01Z"),
        dict(published_at="2025-12-31T16:00:01Z"),
        dict(published_at="2025-12-31"),
        dict(obtained_at=None),
    ):
        (result,) = analyze(dict(report, evidence=[dict(row, **patch)]))
        assert result["evidence_ids"] == [] and result["binding"] == ["測試"]
    # A usable disclosure suppresses the raw event, including when it contains no sufficient data.
    assert (
        analyze(
            dict(
                report,
                evidence=[
                    dict(row, quote="本月訂單需求 120 件，"),
                    dict(row, id="a:2", quote="組裝產能 80 件。"),
                ],
            )
        )
        == []
    )


def test_compact_visible_evidence_deduplication_and_limit():
    evidence = [
        dict(id=f"a:{i}", synthetic=False, kind="disclosure", quote=MONTH + MONTH) for i in range(7)
    ]
    rows = analyze({"evidence": evidence})
    assert [r["evidence_ids"] for r in rows] == [[f"a:{i}"] for i in range(4)]
