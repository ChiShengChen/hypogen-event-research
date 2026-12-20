"""Offline workbench adapter. Outcomes are joined only in the review step."""

from typing import Literal

from fastapi import APIRouter, HTTPException

from . import analyst_numbers
from . import tw_earnings as model

router = APIRouter()
Policy = Literal["active", "latest"]


@router.post("/earnings/tw/analyst")
def analyst_forecast(payload: analyst_numbers.Packet):
    """Calendar-quarter scenarios using only the supplied sources."""
    return analyst_numbers.forecast(payload)


@router.get("/earnings/tw/analyst/{code}")
def analyst_example(
    code: str, stage: Literal["input", "draft", "update", "review"] = "draft"
):
    from research.hypogen2.analyst_numbers import replay

    if code not in replay.CODES:
        raise HTTPException(status_code=404, detail="找不到該公司。")
    payload = replay.packet(code)
    if stage == "input":
        return payload.model_dump(mode="json")
    result = analyst_numbers.forecast(payload)
    if stage in ("update", "review"):
        result["revision"] = replay.revision(payload)
    if stage == "review":
        result["review"] = replay.review(result)
    return result


def choose(report, policy):
    # Force only the first question. Evidence updates and stopping remain identical.
    if policy == "latest" and not report["observations"]:
        report = {**report, "next_month": max(report["gains_m"])}
    return {**report, "policy": policy}


@router.post("/earnings/tw/forecast")
def custom(payload: model.Request, policy: Policy = "active"):
    """Evaluate a supplied information set only. No web, model, archive or store calls."""
    return choose(model.forecast(payload), policy)


@router.get("/earnings/tw/example/{code}")
def example(
    code: str,
    stage: Literal["input", "draft", "one", "auto", "review"] = "draft",
    policy: Policy = "active",
):
    """Historical replays. Return one stage and only the evidence paid for by that stage."""
    from research.hypogen2.tw_earnings import replay

    events, years = replay.archive()
    if code not in events:
        raise HTTPException(status_code=404, detail="找不到該公司。")
    brief = replay.prepare(years, code, replay.TARGET, events[code])
    if stage == "input":
        return model.Request(brief=brief).model_dump(mode="json")
    limit = {"draft": 0, "one": 1, "auto": 2, "review": 2}[stage]
    stages = replay.trace(
        years, code, brief, limit, brief.query_dates[1] if policy == "latest" else None
    )
    card = choose(stages[-1], policy)
    card["history_sources"] = {
        str(y): r.source for (c, y), r in years.items() if c == code
    }
    card["revisions"] = [s["lead"] for s in stages]
    if stage == "review":
        from .analyst_coverage import Release
        from .tw_earnings import sign

        outcome = next(o for o in replay.read("outcomes.json") if o["code"] == code)
        release = Release.model_validate(outcome["release"])
        truth = float(release.actual.revenue)
        if (
            release.issuer != events[code].issuer
            or release.currency != "TWD"
            or release.scale != "millions"
            or release.period_end.isoformat() != "2025-09-30"
            or release.published_at.date() <= brief.cutoff
        ):
            raise HTTPException(
                status_code=422, detail="季報的公司、期間、時點或幣別不符。"
            )
        card["review"] = {
            "actual_m": truth,
            "comment": outcome["comment"],
            "source": release.source_url,
            "locator": release.locator,
            "published": release.published_at.date().isoformat(),
            "direction_hit": sign(truth - card["previous_m"])
            == card["lead"]["direction"],
            "errors_pct": [
                round(100 * abs(s["total_m"] / truth - 1), 4) for s in card["revisions"]
            ],
            "fixed_m": next(
                r for r in replay.read("predictions.json")["cases"] if r["code"] == code
            )["forecast_m"],
        }
    return card
