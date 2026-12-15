"""Immutable per-revision V17 observations. Facts are analyst supplied, never read by the generator."""
from datetime import datetime, timezone
from decimal import Decimal
import json
import operator
from urllib.parse import urlsplit

from pydantic import AwareDatetime, Field, field_validator

from .competing import SYMBOLS, has_threshold
from .earnings import EarningsError
from .schema import Amount, Nonempty, Schema

OPS = {k: getattr(operator, k) for k in SYMBOLS}


class Observation(Schema):
    card_id: Nonempty
    metric: Nonempty
    period: Nonempty
    unit: Nonempty
    value: Amount
    published_at: AwareDatetime
    source: str = Field(min_length=10, max_length=2048)
    excerpt: str = Field(min_length=4, max_length=1600)

    @field_validator("source")
    @classmethod
    def source_link(cls, value):
        url = urlsplit(value)
        if url.scheme != "https" or not url.hostname or url.username or url.password:
            raise ValueError("請提供 HTTPS 公開來源")
        return value


def watchlist(report):
    if "competition" not in report:
        raise EarningsError("只有 V17 報告提供這種覆核清單")
    cases = {g["stance"]: g["cases"][0] for g in report["stance_cases"] if g["cases"]}
    result = {}
    for card in report["hypothesis_shortlist"]["candidates"]:
        case = cases[card["stance"]]
        result[card["id"]] = dict(
            card_id=card["id"], stance=card["stance"], title=case["title"], proxy=card["proxy"],
            metric=case["public_metric"], period=case["observation_period"], due=case["review_by"],
            source=case["public_source"], test=card["test"],
        )
    return result


def status(db, report, now=None):
    now = now or datetime.now(timezone.utc)
    rows = watchlist(report)
    with db.connection() as conn:
        saved = {key: {"recorded_at": ts, **json.loads(raw)} for key, ts, raw in conn.execute(
            "SELECT action_key, recorded_at, payload FROM earnings_log "
            "WHERE report_id=? AND revision=? AND kind='v17_observation'",
            (report["report_id"], report["revision"]))}
    for k, item in rows.items():
        result = saved.get(k)
        item["resolution"] = result
        item["status"] = (result["outcome"] if result else "manual" if item["test"] is None else
                          "overdue" if now.date().isoformat() > item["due"] else "pending")
    return {"items": list(rows.values()), "as_of": report["as_of"]}


def record(db, report, observation, now=None):
    now = now or datetime.now(timezone.utc)
    item = watchlist(report).get(observation.card_id)
    if not item or not item["test"]:
        raise EarningsError("找不到可自動判定的已覆核門檻")
    test = item["test"]
    if (observation.metric, observation.period, observation.unit) != (item["metric"], item["period"], test["unit"]):
        raise EarningsError("指標、期間及單位必須逐字對應原稿")
    published = observation.published_at.astimezone(timezone.utc)
    if not (datetime.fromisoformat(report["as_of"]) < published <= now and published.date().isoformat() <= item["due"]):
        raise EarningsError("來源需於截點後、覆核日以內公布，且不晚於現在")
    # A literal-value check does not authenticate an excerpt or its attribution.
    if not has_threshold(observation.excerpt, observation.value, observation.unit):
        raise EarningsError("須提供含相同數值的公開摘錄，百分比請保留 %")
    passed = OPS[test["op"]](observation.value, Decimal(test["threshold"]))
    payload = dict(observation=observation.model_dump(mode="json"), outcome="met" if passed else "missed",
                   proxy=item["proxy"], test=test)
    return db._earnings_action(report["report_id"], report["revision"], "v17_observation",
                               observation.card_id, payload, now)
