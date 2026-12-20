"""Ledger, date and financial consistency checks with synthetic statements."""

import csv
import io
from hashlib import sha256

import pytest

from research_app.desk import intake
from research_app.desk.workflow import Submission


def write(rows):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, fieldnames=intake.HEADER)
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def rows():
    return list(csv.DictReader(io.StringIO(intake.template())))


def test_unchanged_json_has_no_csv_and_csv_preserves_bytes():
    origin, data, _, audit = intake.convert(intake.template())
    plain = Submission(origin=origin, data=data, request_id="csv-validation")
    assert "intake_csv" not in plain.model_dump()
    assert audit["sha256"] == sha256(intake.template().encode()).hexdigest()
    assert audit["observed"] == 2 and audit["months"] == 42
    assert audit["method"] == "reported"
    assert all(r["gap_m"] == 0 for r in audit["quarters"])


def test_ytd_is_only_for_flows_and_resets_in_january():
    sample = rows()
    sums = {}
    for row in sample[-6:]:
        row["kind"] = "ytd"
        if row["period"].endswith("Q1"):
            sums = {}
        for k in intake.FLOWS:
            sums[k] = sums.get(k, 0) + int(row[k])
            row[k] = str(sums[k])
    _, converted, _, audit = intake.convert(write(sample))
    assert converted == intake.convert(intake.template())[1]
    assert audit["quarters"][-1]["eps"] == -0.07
    assert audit["quarters"][-1]["shares_m"] == 100


def test_conversion_thousands_and_utf8_bom():
    sample = rows()
    for row in sample:
        row["unit"] = "TWD_k"
        for k in intake.FLOWS:
            if row[k]:
                row[k] = str(int(float(row[k]) * 1000))
    assert (
        intake.convert("\ufeff" + write(sample))[1]
        == intake.convert(intake.template())[1]
    )


@pytest.mark.parametrize(
    "index,key,value",
    [
        (-1, "code", "1234"),
        (-1, "sector", "Other"),
        (-1, "kind", "ytd"),
        (-1, "period", "2025Q3"),
        (-1, "net_group", "-9"),
        (-1, "noncontrolling", "0"),
        (-1, "preferred", "1"),
        (-1, "revenue", "1046"),
        (-1, "weighted_shares_m_q", "-1"),
        (-1, "weighted_shares_m_q", "9"),
        (-1, "basic_eps_q", "0.8"),
        (-1, "published", "2025-09-28"),
        (-1, "obtained", "2025-09-21"),
        (-1, "obtained", "2025-06-21"),
        (1, "period", "2022-02"),
        (1, "published", "2022-01-31"),
        (1, "source", "http://example.org/"),
        (1, "revenue", "=10+1"),
        (1, "revenue", "NaN"),
        (1, "revenue", "inf"),
        (1, "revenue", "1,000"),
        (0, "kind", "quarter"),
        (1, "kind", "event"),
        (-1, "unit", "TWD_k"),
        (-1, "kind", "cumulative"),
        (-1, "source", "https://name@example.org"),
        (-1, "gross", "2000"),
        (-1, "net_owner", ""),
    ],
)
def test_bad_row_fails(index, key, value):
    sample = rows()
    sample[index][key] = value
    with pytest.raises(ValueError):
        intake.convert(write(sample))


@pytest.mark.parametrize(
    "text",
    [
        "",
        "a" * 65537,
        "a\x00b",
        intake.template().replace("issuer", "code"),
        intake.template() + '\n"unclosed',
    ],
)
def test_bad_file_fails(text):
    with pytest.raises(ValueError):
        intake.convert(text)


def test_inferred_and_unavailable_denominators_are_distinct():
    sample = rows()
    sample[-1]["weighted_shares_m_q"] = ""
    assert intake.convert(write(sample))[3]["method"] == "implied_median"
    for row in sample[-4:]:
        row.update(
            net_group="0",
            noncontrolling="0",
            net_owner="0",
            basic_eps_q="0",
            weighted_shares_m_q="",
        )
    assert intake.convert(write(sample))[3]["method"] == "unstable_or_missing"
