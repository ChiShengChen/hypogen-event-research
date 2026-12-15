"""Convert one locally saved SEC Company Facts snapshot to a dated operating baseline."""

import argparse
from datetime import date, datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import re

from benchmarks.earnings_cases import TICKERS, disclosure, filing_index
from research_app.earnings_baseline import Book, Record, fmt


def prepare(facts, *, issuer, period_end, fiscal_quarter, obtained_at, tax_rate):
    if obtained_at.utcoffset() is None:
        raise ValueError("請提供快照取得時間與時區")
    if obtained_at.date() >= period_end:
        raise ValueError("快照須在預估期末前取得")
    cik = str(int(facts["cik"])).zfill(10)
    if issuer != facts.get("entityName") and TICKERS.get(issuer) != cik:
        raise ValueError("請使用資料中的公司全名，或已知 CIK 的代號")
    # Reuse the benchmark's single-quarter, same-filing revenue, cost, share and EPS consistency checks.
    candidates = [
        f
        for f in filing_index(facts).values()
        if f["fp"] == fiscal_quarter
        and 350 <= (period_end - f["end"]).days <= 380
        and f["filed"] < obtained_at.astimezone(timezone.utc).date()
    ]
    if len(candidates) != 1:
        raise ValueError("找不到唯一已公開、可核對的去年同期 10-Q。申報當日保守略過")
    quarter = candidates[0]
    if not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", quarter["accession"]):
        raise ValueError("無效的申報編號")
    doc = disclosure(cik, "history", quarter)
    v = {k: pair[0] for k, pair in quarter["values"].items()}
    row = Record(
        issuer=issuer,
        period_end=period_end,
        duration="quarter",
        basis="US_GAAP",
        currency="USD",
        scope="consolidated",
        kind="history",
        source=doc["source"],
        provider="SEC Company Facts · 10-Q",
        published_at=doc["published_at"],
        obtained_at=obtained_at,
        history={
            "period_end": quarter["end"],
            "revenue": v["revenue"],
            "gross_margin": fmt(v["gross"] / v["revenue"]),
            "opex": v["gross"] - v["operating_income"],
            "net_income": v["net"],
            "diluted_shares": v["shares"],
            "tax_rate": tax_rate,
        },
    )
    return Book(rows=[row])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("facts", type=Path)
    parser.add_argument("--issuer", required=True)
    parser.add_argument("--fiscal-quarter", required=True, choices=["Q1", "Q2", "Q3"])
    parser.add_argument("--period-end", required=True, type=date.fromisoformat)
    parser.add_argument("--obtained-at", required=True, type=datetime.fromisoformat)
    parser.add_argument("--tax-rate", required=True, type=Decimal)
    options = vars(parser.parse_args())
    facts = json.loads(options.pop("facts").read_bytes(), parse_float=Decimal)
    print(prepare(facts, **options).model_dump_json(indent=2, exclude_none=True))
