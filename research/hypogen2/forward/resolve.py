"""Read-only outcome join. Never infer an unrealised or undisclosed result."""

import argparse
import json
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
from statistics import mean
from typing import Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from pydantic import Field, model_validator

from research.hypogen2.tw_earnings.replay import encode
from research_app.driver_search import Rate, movements
from research_app.schema import Schema
from research_app.tw_earnings import check_link, sign

from .freeze import ROOT, input_hashes

LOCK = "2a8582f1aface46a155235a336f5188db4b0cedddf9346873940687deb090a12"
COMMIT = "992709c937cd39898b87b7fbd706ce25bd93eeae"
HOSTS = {
    "2330": "tsmc.com",
    "2303": "umc.com",
    "2408": "nanya.com",
    "2454": "mediatek.com",
    "mcd1": "mcd-holdings.co.jp",
    "uniqlo1": "fastretailing.com",
    "eva1": "evaair.com",
    "eva2": "evaair.com",
}


def register():
    content = (ROOT / "register.json").read_bytes()
    if sha256(content).hexdigest() != LOCK:
        raise ValueError("預測文件已改變，停止核對。")
    snapshot = json.loads(content)
    if snapshot["inputs"] != input_hashes():
        raise ValueError("封存的原始資料或規格已改變，停止核對。")
    return snapshot


def today():
    return datetime.now(ZoneInfo("Asia/Taipei")).date()


class Actual(Schema):
    id: str
    issuer: str
    period: str
    metric: str
    scope: str
    unit: Literal["TWD_m", "YoY_pct"]
    comparison: Literal["yoy", "qoq"]
    status: Literal["reported", "not_disclosed", "redefined"] = "reported"
    published: date
    source: str = Field(max_length=2048)
    locator: str = Field(min_length=3, max_length=500)
    value: float | None = Field(default=None, strict=True)
    factors_pct: dict[str, Rate] = Field(default_factory=dict, max_length=3)
    factor_text: str | None = Field(default=None, min_length=3, max_length=2000)

    @model_validator(mode="after")
    def valid(self):
        check_link(self.source)
        host = urlsplit(self.source).hostname
        domain = HOSTS.get(self.id)
        if not domain or not (host == domain or host.endswith("." + domain)):
            raise ValueError("須提供相符公司的官網公告。")
        if self.status == "reported":
            if self.value is None or (
                self.value <= 0 if self.unit == "TWD_m" else self.value <= -100
            ):
                raise ValueError("請提供同口徑的正金額，或百分比漲跌。")
        elif self.value is not None or self.factors_pct or self.factor_text:
            raise ValueError("未揭露和改口徑的項目不能填結果。")
        if self.factors_pct and self.factor_text:
            raise ValueError("因素請擇一提供變動百分比或原文。")
        return self


class Batch(Schema):
    outcomes: list[Actual] = Field(default_factory=list, max_length=8)


def check(row, actual, clock):
    for key in ("id", "issuer", "period", "scope", "metric", "unit", "comparison"):
        if row[key] != getattr(actual, key):
            raise ValueError("期別、指標、幣別或公司不符。")
    deadline = date.fromisoformat(row["deadline"])
    if not date(2026, 12, 31) < actual.published <= clock:
        raise ValueError("只能以觀測期結束後且已公開的資料驗收。")
    if actual.status == "not_disclosed" and clock < deadline:
        raise ValueError("驗收期限前仍須保留待公布。")
    record = {
        "id": row["id"],
        "status": actual.status,
        "source": actual.source,
        "published": actual.published.isoformat(),
        "locator": actual.locator,
        "late": actual.published > deadline,
    }
    if actual.status != "reported":
        return record
    predicted = row["expected"]
    if actual.factor_text:
        if row["id"] != "2408":
            raise ValueError("月報請提供年度變動百分比。")
        facts = movements(actual.factor_text)
        if not facts:
            raise ValueError("無法擷取因素原文。")
        observed = {k: v["direction"] for k, v in facts.items()}
    else:
        observed = {k: sign(v) for k, v in actual.factors_pct.items()}
    if set(observed) - set(predicted):
        raise ValueError("因素名稱與封存名單不符。")
    value = actual.value
    rate = value if row["unit"] == "YoY_pct" else (value / row["base"] - 1) * 100
    if row["comparison"] == "qoq":
        errors = {
            k: 100 * abs(v / value - 1)
            for k, v in {"model": row["value"], **row["baselines_m"]}.items()
        }
    else:
        errors = {
            k: abs(v - rate)
            for k, v in {"model": row["growth_pct"], **row["baselines_pct"]}.items()
        }
    return {
        **record,
        "actual": value,
        "growth_pct": rate,
        "errors": errors,
        "direction_hit": sign(rate) == sign(row["growth_pct"]),
        "factor_directions": observed,
        "missing_factors": sorted(set(predicted) - set(observed)),
        "pair_hit": observed == predicted
        if predicted and set(observed) == set(predicted)
        else None,
    }


def resolve(batch, clock=None):
    clock = clock or today()
    snapshot = register()
    rows = {r["id"]: r for r in snapshot["cases"]}
    submitted = {o.id: o for o in batch.outcomes}
    if len(submitted) != len(batch.outcomes) or set(submitted) - set(rows):
        raise ValueError("重複或未知項目。")
    results = [
        check(r, submitted[k], clock)
        if k in submitted
        else {
            "id": k,
            "status": "overdue"
            if clock > date.fromisoformat(r["deadline"])
            else "pending",
        }
        for k, r in rows.items()
    ]
    summary = {}
    for group, key in (("qoq", "quarter_mape"), ("yoy", "monthly_mae_pp")):
        reported = [
            r
            for r in results
            if r["status"] == "reported" and rows[r["id"]]["comparison"] == group
        ]
        summary[key] = {
            "n": len(reported),
            "always_up_hits": sum(r["growth_pct"] > 0 for r in reported)
            if reported
            else None,
            "scheduled": sum(c["comparison"] == group for c in rows.values()),
            "hits": sum(r["direction_hit"] for r in reported) if reported else None,
            "errors": {
                k: round(mean(r["errors"][k] for r in reported), 6)
                for k in reported[0]["errors"]
            }
            if reported
            else None,
        }
    pairs = [r["pair_hit"] for r in results if r.get("pair_hit") is not None]
    return {
        "sha256": LOCK,
        "as_of": clock.isoformat(),
        "summary": summary,
        "pairs": {
            "scheduled": sum(bool(c["expected"]) for c in rows.values()),
            "n": len(pairs),
            "hits": sum(pairs) if pairs else None,
            "both_up_hits": sum(
                all(d == 1 for d in r["factor_directions"].values())
                for r in results
                if r.get("pair_hit") is not None
            )
            if pairs
            else None,
        },
        "results": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence", nargs="?", type=Path)
    args = parser.parse_args()
    payload = (
        Batch.model_validate_json(args.evidence.read_bytes())
        if args.evidence
        else Batch()
    )
    print(encode(resolve(payload)), end="")
