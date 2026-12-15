"""Retrospective Tesla consensus reconciliation, separate from live forecasts and their scores."""

import csv
from datetime import date, datetime, timedelta
from decimal import Decimal
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.consensus_feed import tesla_table, tesla_url
from research_app.earnings_baseline import Book, Record, band, fmt, gap
from research_app.store import Store

HERE = Path(__file__).parent
D = Decimal


def reconcile(actual, raw, observed):
    period = actual["period"]
    records = tesla_table(raw, period, observed)
    quarter = {r.metric: r for r in records if r.duration == "quarter"}
    annual = {r.metric: r for r in records if r.duration == "year"}
    eps = quarter["eps"]
    if (
        tesla_url(period) != actual["consensus_url"]
        or not eps.panel.release_date < date.fromisoformat(actual["release_date"]) <= observed.date()
    ):
        raise ValueError("共識來源或發布順序不符")
    rows = list(csv.reader(StringIO(raw.decode()), delimiter="\t"))[4:]

    def estimate(label):
        (r,) = [r for r in rows if r[0] == label]
        if len(r) != 9 or int(r[4]) != eps.panel.count:
            raise ValueError("共識資料不完整或樣本數不同")
        return D(r[1].replace(",", ""))

    gross = estimate("Gross profit")
    opex = -estimate("Operating Expenses GAAP")
    operating = estimate("Income (loss) from operations")
    gross_delta = D(actual["gross_profit"]) - gross
    opex_delta = D(actual["opex"]) - opex
    op_delta = D(actual["op_income"]) - operating
    if D(actual["gross_profit"]) - D(actual["opex"]) != D(actual["op_income"]):
        raise ValueError("實績損益未對帳")
    # Independent rounded means can differ by $1m from the difference of rounded means.
    residual = op_delta - (gross_delta - opex_delta)
    if abs(residual) > 1:
        raise ValueError("共識營業利益不符")
    difference = gap(actual["eps"], band(eps.model_dump(mode="json")))
    return records, dict(
        period=period,
        source=eps.source,
        posted=eps.panel.release_date.isoformat(),
        released=actual["release_date"],
        inputs=eps.panel.count,
        mean=fmt(eps.low),
        median=fmt(eps.panel.median),
        diluted_eps=actual["eps"],
        actual_minus_mean=difference["vs_mid"],
        actual_minus_median=difference["vs_median"],
        revenue_delta_m=fmt(D(actual["revenue"]) - quarter["revenue"].low / 1000000),
        gross_profit_delta_m=fmt(gross_delta),
        expense_delta_m=fmt(opex_delta),
        operating_delta_m=fmt(op_delta),
        rounded_mean_residual_m=fmt(residual),
        fy_estimate=fmt(annual["eps"].low),
    )


def replay():
    inputs = HERE / "inputs"
    source = json.loads((inputs / "actuals.json").read_text())
    observed = datetime.fromisoformat(source["observed_at"])
    actual = Record.model_validate(source["interim"])
    rows = [actual]
    periods = []
    for item in source["quarters"]:
        records, summary = reconcile(item, (inputs / (item["period"] + ".tsv")).read_bytes(), observed)
        periods.append(summary)
        rows.extend(r for r in records if r.duration == "year")
    book = Book(rows=rows)
    # Only annual estimates and the public nine-month disclosure enter this research report.
    # No quarterly outcomes are routed through the hypothesis generator.
    event = dict(
        research_target="Tesla",
        event_text="Tesla 若要達到第三季財報公布前的全年 EPS 共識，第四季還需多少獲利？",
        as_of=(observed + timedelta(seconds=1)).isoformat(),
    )
    with TemporaryDirectory() as temp, patch.dict("os.environ", {"RESEARCH_BASELINE_FILE": ""}), TestClient(
        create_app(Store(Path(temp) / "app.db"), Fixture())
    ) as client:
        response = client.post("/events", json=event)
        response.raise_for_status()
        url = f"/reports/{response.json()['report_id']}/revisions/1/forecast-translation/baselines"
        child = client.post(url, json=book.model_dump(mode="json", exclude_none=True))
        child.raise_for_status()
        (result,) = child.json()["forecast_translation"]["baselines"]
        assert result["key"]["period_end"] == source["annual_end"]
        assert result["remaining_quarter"]["predates_interim"] and "eps_gap" not in result
    return book, dict(
        mode="retrospective_only",
        observed_at=source["observed_at"],
        actuals=source["source"],
        quarters=periods,
        annual=result,
    )


if __name__ == "__main__":
    book, result = replay()
    (HERE / "tesla.json").write_text(
        book.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8"
    )
    (HERE / "results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
