"""Hypogen Analyst API v1. No database, model credentials, network or outcome joins."""

from datetime import datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Response
from pydantic import Field, model_validator

from . import analyst_numbers
from . import analyst_v3 as model
from .desk import (
    continuation,
    excess,
    expectation,
    horizon,
    inquiry,
    joint,
    repricing,
    shadow,
    strategy,
    transmission,
    turns,
)
from .desk import reaction as reaction  # noqa: PLC0414 -- public adapter import
from .schema import Schema

PATH = "/api/hypogen/v1/analyst"
VERSION = "hypogen.analyst.v1"


QueryCost = Annotated[float, Field(strict=True, ge=0, le=1000)]


class AnalystRequest(Schema):
    pricing: horizon.Pricing | None = None
    research_options: transmission.Options | None = None
    query_cost: QueryCost | None = None
    packet: analyst_numbers.Packet
    sector: str = Field(default="未分類", min_length=1, max_length=40)
    evidence: list[model.Evidence] = Field(default_factory=list, max_length=5)
    catalog: list[model.Evidence] = Field(default_factory=list, max_length=5)
    budget: int = Field(default=2, ge=0, le=5, strict=True)

    def operating(self, *, include_catalog=False):
        # Market prices belong to four-quarter scenarios only.
        return model.Input(
            packet=self.packet.model_copy(update={"market": None}),
            sector=self.sector,
            evidence=self.evidence + (self.catalog if include_catalog else []),
        )

    @model_validator(mode="after")
    def point_in_time(self):
        # Validate even unselected entries, including duplicates across both lists.
        self.operating(include_catalog=True)
        if self.research_options:
            self.research_options.validate_for(self.packet)
        if self.pricing and (self.pricing.code, self.pricing.as_of) != (
            self.packet.code,
            self.packet.as_of,
        ):
            raise ValueError("估值公司與基準日須和研究資料一致。")
        if self.packet.as_of > datetime.now(ZoneInfo("Asia/Taipei")).date():
            raise ValueError("研究截止日晚於今天。")
        return self


class AnalystResult(Schema):
    schema_id: Literal["hypogen.analyst.v1"] = VERSION
    annual: dict
    singleQuarter: dict
    driverEvidence: list[model.Evidence]
    research: dict


def driver_questions(report):
    """Use the same checks for local receipts and optional document search."""
    questions = list(report["checks"])
    if any(q["field"] == "volume_ratio" for q in questions):
        # When units aren't available, either independent price or unit
        # cost constrains the same split. Keep both subject to the budget.
        questions.extend(
            [
                {
                    "field": "price_ratio",
                    "check": "由同口徑實現單價與營收反推出貨量，核對產品組合。",
                },
                {
                    "field": "unit_cost_ratio",
                    "check": "由單位成本與預估銷貨成本反推出貨量，核對存貨口徑。",
                },
            ]
        )
    return questions


def operating_plan(request: AnalystRequest, history=()):
    """Pure operating forecast, before any historical research lookups."""
    pending = {e.field: e for e in request.catalog}
    current = request.operating()
    history = tuple(history)
    report = model.forecast(current, history)
    steps = []
    for _ in range(request.budget):
        if report["decision"] == "blocked":
            break
        questions = driver_questions(report)
        item = next((q for q in questions if q["field"] in pending), None)
        if item is None:
            break
        field = item["field"]
        receipt = pending.pop(field)
        current = model.Input(
            packet=current.packet,
            sector=current.sector,
            evidence=[*current.evidence, receipt],
        )
        newer = model.forecast(current, history)
        steps.append(
            {
                "field": field,
                "check": item["check"],
                "source": receipt.source,
                "before_eps": report["v3"]["eps"],
                "after_eps": newer["v3"]["eps"],
                "before_driver": report["drivers"]["status"],
                "after_driver": newer["drivers"]["status"],
            }
        )
        report = newer
    return current, report, steps, pending


def analyze(request: AnalystRequest, *, history=()) -> AnalystResult:
    """Only Desk may supply trusted, tenant-scoped feedback in process."""
    history = tuple(history)
    current, report, steps, pending = operating_plan(request, history)
    research = {
        "v6_shadow": shadow.compare(current, report),
        "rechecks": steps,
        "unused": sorted(pending),
    }
    research["turn_v7"] = turns.review(current, report | research)
    research["core_version"] = "1.5"
    options = request.research_options or transmission.Options()
    research["horizon_v9"] = horizon.review(current, report | research, request.pricing)
    research["guard_v10"] = strategy.guard(research["horizon_v9"].get("valuation"))
    graph, session = strategy.review(
        current,
        report | research,
        history,
        request.budget - len(steps),
        request.query_cost if request.query_cost is not None else strategy.DEFAULT_COST,
        gate=continuation.GATE if options.stopping == "v13" else None,
    )
    research["graph_v11"] = graph
    research["acquisition_v12"] = session
    research["stopping_v13"] = {
        "policy": options.stopping,
        "published": False,
        "status": session["status"],
        "decision": session.get("continuation"),
    }
    research["transmission_v14"] = transmission.review(
        options.chain, current.packet, report
    )
    research["expectation_v15"] = expectation.review(
        current.packet, research["horizon_v9"], options.consensus
    )
    research["repricing_v16"], research["multiple_v17"] = repricing.review(
        research["horizon_v9"], request.pricing
    )
    research["regime_v19"], research["joint_v20"], research["selective_v21"] = (
        joint.review(
            options.market,
            research["repricing_v16"],
            request.pricing.close if request.pricing else None,
        )
    )
    research["excess_v22"] = excess.review(research["repricing_v16"])
    # V8 only consumes receipts already opened, never a second budget.
    research["inquiry_v8"] = inquiry.review(
        current,
        report | research,
        opened={s["field"]: s["answer_pct"] for s in session["steps"]},
    )
    return AnalystResult(
        annual=analyst_numbers.forecast(request.packet),
        singleQuarter=report,
        driverEvidence=current.evidence,
        research=research,
    )


def endpoint(payload: AnalystRequest, response: Response) -> AnalystResult:
    """Stateless forecast. No access to Desk records or actuals."""
    response.headers["Cache-Control"] = "no-store"
    try:
        return analyze(payload)
    except (ArithmeticError, ValueError) as exc:
        raise HTTPException(422, "請核對財報、量價證據及單位。") from exc
