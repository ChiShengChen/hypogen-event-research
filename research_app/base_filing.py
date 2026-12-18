"""Build a small, filing-specific supplement from locally archived SEC Company Facts."""

import argparse
import json
from datetime import date, datetime, timezone
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, model_validator

from . import active_forecast as active
from .earnings import EarningsError
from .schema import Amount, Schema
from .sec_quarters import Snapshot

EPS = "EarningsPerShareDiluted"
DISCONTINUED = "DiscontinuedOperationIncomeLossFromDiscontinuedOperationNetOfTaxPerDilutedShare"
CHARGES = (
    "GoodwillImpairmentLoss",
    "AssetImpairmentCharges",
    "ImpairmentOfLongLivedAssetsHeldForUse",
    "ImpairmentOfIntangibleAssetsExcludingGoodwill",
)
SALES = ("GainLossOnSaleOfBusiness", "GainLossOnDispositionOfAssets", "GainLossOnDispositionOfAssets1")
TAGS = (DISCONTINUED, *CHARGES, *SALES)
Hash = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class BaseFiling(Schema):
    cik: Annotated[str, Field(pattern=r"^[0-9]{10}$")]
    accession: Annotated[str, Field(pattern=r"^[0-9]{10}-[0-9]{2}-[0-9]{6}$")]
    fp: Literal["Q2", "Q3"]
    filed: date
    end: date
    start: date | None
    eps: Amount | None
    snapshot_sha256: Hash
    raw_sha256: Hash
    facts: dict[str, Amount] = Field(max_length=len(TAGS))
    rejected: list[str] = Field(max_length=len(TAGS))

    @model_validator(mode="after")
    def consistent(self):
        if (
            not set(self.facts).union(self.rejected) <= set(TAGS)
            or self.facts.keys() & set(self.rejected)
            or len(self.rejected) != len(set(self.rejected))
        ):
            raise ValueError("無法辨認或重複的基準科目")
        if self.start is None:
            if self.eps is not None or self.facts:
                raise ValueError("缺少唯一的單季稀釋 EPS，不可採用其他科目")
        elif self.eps is None or not 75 <= (self.end - self.start).days + 1 <= 110:
            raise ValueError("基準資料必須來自同一單季")
        if any(self.facts.get(tag, 0) < 0 for tag in CHARGES):
            raise ValueError("減損費用只接受非負原值")
        return self

    def validate_source(self, book, base):
        if (
            self.cik != book.cik
            or self.snapshot_sha256 != book.sha256
            or self.accession != base.accession
            or self.fp != base.fp
            or self.end != base.end
            or self.filed != base.filed
            or (self.eps is not None and self.eps != base.eps)
        ):
            raise EarningsError(f"{book.issuer} 的基準科目與去年同期申報不符")


def unit(tag):
    return "USD/shares" if tag in (EPS, DISCONTINUED) else "USD"


def extract(raw, book, base):
    """Read only the exact historical filing. A later comparative or a YTD fact is ineligible."""
    data = json.loads(raw, parse_float=str)
    if str(int(data["cik"])).zfill(10) != book.cik:
        raise EarningsError("原始資料與季報快照的公司不同")
    gaap = data["facts"]["us-gaap"]

    def values(tag):
        result = set()
        for row in gaap.get(tag, {}).get("units", {}).get(unit(tag), []):
            if (
                row.get("form") != "10-Q"
                or row.get("fp") != base.fp
                or row.get("accn") != base.accession
                or row.get("end") != base.end.isoformat()
                or row.get("filed") != base.filed.isoformat()
                or not row.get("start")
            ):
                continue
            start = date.fromisoformat(row["start"])
            if 75 <= (base.end - start).days + 1 <= 110:
                result.add((start, D(str(row["val"]))))
        return result

    ref = active.unique(values(EPS))
    start, eps = ref if ref and ref[1] == base.eps else (None, None)
    facts, rejected = {}, []
    for tag in TAGS:
        rows = values(tag)
        if not rows:
            continue
        pair = active.unique(rows)
        if not pair or pair[0] != start or (tag in CHARGES and pair[1] < 0):
            rejected.append(tag)
        else:
            facts[tag] = pair[1]
    return BaseFiling(
        cik=book.cik,
        snapshot_sha256=book.sha256,
        raw_sha256=sha256(raw).hexdigest(),
        accession=base.accession,
        fp=base.fp,
        end=base.end,
        filed=base.filed,
        start=start,
        eps=eps,
        facts=facts,
        rejected=rejected,
    )


def supplement(snapshots, cache, cutoff):
    result = {}
    for raw in snapshots:
        book = Snapshot.model_validate(raw)
        if book.issuer in result:
            raise EarningsError("公司重複")
        visible = active.visible(active.Request(snapshot=book), cutoff)
        _, _, base, _ = active.context(visible, cutoff, None)
        source = (cache / (book.cik + ".json")).read_bytes()
        result[book.issuer] = extract(source, book, base).model_dump(mode="json")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="Directory of ten-digit CIK.json files")
    parser.add_argument("snapshots", type=Path, nargs="+", help="Snapshot, array or cases bundle")
    parser.add_argument("--cutoff", required=True, type=date.fromisoformat, help="YYYY-MM-DD UTC")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    books = []
    for path in args.snapshots:
        obj = json.loads(path.read_bytes(), parse_float=str)
        books.extend(obj if isinstance(obj, list) else obj["cases"].values() if "cases" in obj else [obj])
    at = datetime.combine(args.cutoff, datetime.max.time(), tzinfo=timezone.utc)
    records = supplement(books, args.cache, at)
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump(records, handle, indent=2)
        handle.write("\n")
