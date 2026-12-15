"""Single-quarter SEC inputs shared by historical benchmarks and the V22 and V23 evidence readers."""

import argparse
import json
from datetime import date, datetime, time, timezone
from decimal import Decimal, localcontext
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, model_validator

from .schema import Amount, Nonempty, Schema

TAGS = {
    "revenue": (
        ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"),
        "USD",
    ),
    "gross": (("GrossProfit",), "USD"),
    "cogs": (("CostOfRevenue", "CostOfGoodsAndServicesSold"), "USD"),
    "operating_income": (("OperatingIncomeLoss",), "USD"),
    "net": (("NetIncomeLoss", "ProfitLoss"), "USD"),
    "shares": (("WeightedAverageNumberOfDilutedSharesOutstanding",), "shares"),
    "eps": (("EarningsPerShareDiluted",), "USD/shares"),
}


def filing_index(data):
    filings = {}
    for name, (tags, unit) in TAGS.items():
        for tag in tags:
            for row in data["facts"]["us-gaap"].get(tag, {}).get("units", {}).get(unit, []):
                if row["form"] != "10-Q" or row.get("fp") not in {"Q1", "Q2", "Q3"} or "start" not in row:
                    continue
                end = date.fromisoformat(row["end"])
                duration = end - date.fromisoformat(row["start"])
                filed = date.fromisoformat(row["filed"])
                if not 75 <= duration.days <= 110 or not 0 <= (filed - end).days <= 70:
                    continue
                key = (end, filed, row["accn"], row["fp"])
                filings.setdefault(key, {}).setdefault(name, (Decimal(str(row["val"])), tag))
    per_period = {}
    for (end, filed, accn, fp), values in sorted(filings.items()):
        if not {"revenue", "operating_income", "net", "shares", "eps"} <= values.keys():
            continue
        if "gross" not in values and "cogs" not in values:
            continue
        if not values["shares"][0] > 0 or not values["revenue"][0] > 0:
            continue
        if "gross" not in values:
            values["gross"] = (
                values["revenue"][0] - values["cogs"][0],
                f"{values['revenue'][1]} − {values['cogs'][1]}",
            )
        if values["gross"][0] > values["revenue"][0] or values["operating_income"][0] > values["gross"][0]:
            continue
        with localcontext() as ctx:
            ctx.prec = 40
            eps_proxy = values["net"][0] / values["shares"][0]
        if abs(eps_proxy - values["eps"][0]) > Decimal("0.03"):
            continue
        per_period.setdefault(
            end, {"end": end, "filed": filed, "accession": accn, "fp": fp, "values": values}
        )
    return per_period


def disclosure(cik, identifier, filing):
    available = filing["filed"].isoformat() + "T23:59:59Z"
    details = "；".join(
        f"{name}={value}（{tag}）" for name, (value, tag) in filing["values"].items() if name != "cogs"
    )
    accession = filing["accession"]
    return {
        "id": identifier,
        "source": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{accession}-index.htm",
        "kind": "disclosure",
        "text_format": "summary",
        "availability_basis": "replay_day_end",
        "published_at": available,
        "obtained_at": available,
        "paragraphs": {"income": f"{filing['end']} 結束的單季，US GAAP。美元原值及稀釋股數。{details}。"},
    }


class Quarter(Schema):
    fp: Literal["Q1", "Q2", "Q3"]
    end: date
    filed: date
    accession: Annotated[str, Field(pattern=r"^[0-9]{10}-[0-9]{2}-[0-9]{6}$")]
    revenue: Annotated[Amount, Field(gt=0)]
    gross: Amount
    operating_income: Amount
    net: Amount
    shares: Annotated[Amount, Field(gt=0)]
    eps: Amount
    pretax: Amount | None = None
    income_tax: Amount | None = None

    @property
    def published(self):
        return datetime.combine(self.filed, time(23, 59, 59), timezone.utc)

    @model_validator(mode="after")
    def consistent(self):
        if (self.pretax is None) != (self.income_tax is None):
            raise ValueError("稅前損益與所得稅須來自同一季報且成對提供")
        if not 0 <= (self.filed - self.end).days <= 70:
            raise ValueError("10-Q 公告與期末日期不符")
        if self.gross > self.revenue or self.operating_income > self.gross:
            raise ValueError("損益科目不一致")
        if abs(self.net / self.shares - self.eps) > Decimal("0.03"):
            raise ValueError("淨利與稀釋 EPS 無法對帳")
        return self


class Snapshot(Schema):
    issuer: Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9.-]{0,11}$")]
    entity: Nonempty
    cik: Annotated[str, Field(pattern=r"^[0-9]{10}$")]
    captured_at: AwareDatetime
    sha256: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    quarters: list[Quarter] = Field(min_length=1, max_length=120)

    @model_validator(mode="after")
    def unique(self):
        if len({q.end for q in self.quarters}) != len(self.quarters) or len(
            {q.accession for q in self.quarters}
        ) != len(self.quarters):
            raise ValueError("有重複期別或申報編號")
        if not int(self.cik) or any(
            q.filed > self.captured_at.astimezone(timezone.utc).date() for q in self.quarters
        ):
            raise ValueError("公司編號或快照時間不符")
        return self

    def source(self, q):
        return {
            "quarter": q.fp,
            "period_end": q.end.isoformat(),
            "filed": q.filed.isoformat(),
            "source": f"https://www.sec.gov/Archives/edgar/data/{int(self.cik)}/"
            f"{q.accession.replace('-', '')}/{q.accession}-index.htm",
        }


TAX_TAGS = {
    "pretax": "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    "income_tax": "IncomeTaxExpenseBenefit",
}


def tax_pairs(data):
    """Use only a unique same-start pair from one filing. Never mix YTD and quarter facts."""
    pairs = {}
    for name, tag in TAX_TAGS.items():
        for row in data["facts"]["us-gaap"].get(tag, {}).get("units", {}).get("USD", []):
            if row.get("form") != "10-Q" or not row.get("start") or not row.get("fp"):
                continue
            end, start = date.fromisoformat(row["end"]), date.fromisoformat(row["start"])
            if not 75 <= (end - start).days <= 110:
                continue
            key = (row["accn"], date.fromisoformat(row["filed"]), row["fp"], end)
            pairs.setdefault(key, {}).setdefault(name, set()).add((start, Decimal(str(row["val"]))))
    matched = {}
    for key, fields in pairs.items():
        if not all(len(fields.get(k, ())) == 1 for k in TAX_TAGS):
            continue
        chosen = {name: next(iter(values)) for name, values in fields.items()}
        if len({pair[0] for pair in chosen.values()}) == 1:
            matched[key] = {name: pair[1] for name, pair in chosen.items()}
    return matched


def extract(raw, ticker, cik, captured_at):
    data = json.loads(raw, parse_float=Decimal)
    if str(int(data["cik"])).zfill(10) != cik:
        raise ValueError("SEC 公司編號與指定公司不同")
    rows = []
    taxes = tax_pairs(data)
    for f in filing_index(data).values():
        if f["filed"].year >= 2018:
            rows.append(
                Quarter(
                    **taxes.get((f["accession"], f["filed"], f["fp"], f["end"]), {}),
                    **{k: f[k] for k in ("end", "fp", "filed", "accession")},
                    **{
                        k: f["values"][k][0]
                        for k in ("revenue", "gross", "operating_income", "net", "shares", "eps")
                    },
                )
            )
    return Snapshot(
        issuer=ticker,
        entity=data["entityName"],
        cik=cik,
        sha256=sha256(raw).hexdigest(),
        captured_at=captured_at,
        quarters=rows,
    )


def download(ticker, user_agent):
    """Deliberate CLI action only. Send no report, prompts or analyst assumptions."""
    import httpx

    with httpx.Client(headers={"User-Agent": user_agent}, timeout=40) as client:
        index = client.get("https://www.sec.gov/files/company_tickers.json").raise_for_status().json()
        matches = {str(r["cik_str"]).zfill(10) for r in index.values() if r["ticker"] == ticker}
        if len(matches) != 1:
            raise ValueError("無法確認唯一上市代號")
        cik = matches.pop()
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
        raw = client.get(url).raise_for_status().content
    return extract(raw, ticker, cik, datetime.now(timezone.utc))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download a single SEC Company Facts snapshot for V22 or V23.")
    parser.add_argument("ticker")
    parser.add_argument("--user-agent", required=True, help="Organization and contact address")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    snapshot = download(args.ticker.upper(), args.user_agent)
    args.out.write_text(snapshot.model_dump_json(indent=2) + "\n", encoding="utf-8")
