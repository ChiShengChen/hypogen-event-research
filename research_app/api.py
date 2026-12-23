import os
from contextlib import asynccontextmanager
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from threading import Event as Signal, Thread
from typing import Annotated, Literal

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime, Field, ValidationError, model_validator

from . import analyst_followup
from . import news_gap, news_v4, news_v5, news_v6, news_v7, news_v8, news_v9, news_v10, news_v11, news_v12, news_v13, news_v14_api, news_v15_api, news_v16_api, news_v17_api, news_v18_api, news_v19_api
from . import analyst_core, analyst_coverage, analyst_export, analyst_note, brief_checks, briefs, coverage_export, driver_lab, tw_workbench
from .adapters import AdapterError, configured_adapter, with_generation
from .earnings import EarningsError
from .hypothesis_automation import AutomationConflict, AutomationRequest, execute_run, get_run, start_run
from .hypothesis_questions import SuggestionRequest
from .hypothesis_tree import TreeQuestion
from .joint_session import Conflict, Record, Regenerate, Start, regenerate, session_view
from . import observations, forecast_translation, earnings_baseline, active_forecast, hypothesis_route
from . import mechanism_compiler, receipt_alternatives, receipt_discovery, receipt_inquiry, receipt_preflight, receipt_generation_v2
from . import receipt_challenge, receipt_clarification, receipt_hybrid, settlement, settlement_math
from . import receipt_free_rebuild, receipt_induction, receipt_probe, receipt_rebuild, receipt_recheck, receipt_rival, receipt_stress
from . import adaptive_calibration, adaptive_selection, economic_focus, unified_pool, unified_session
from . import causal_graph, causal_model, causal_session, historical_session, contrast, contrast_session, mechanism_discovery
from .auto_intake import AutoInput, DeepInput, to_event
from .memo_export import printable, workbook
from .memo_workflow import MemoSignoff, freeze, identity, load, sign
from .objective import ReviewRequest, review
from .revision_memo import build_memo
from .revision_bridge import RevisionQuote
from .schema import ConsensusImport, EarningsBranch, Event, ForecastRegistration, ForecastResolution, Question, ResearchReview, Schema
from .store import MissingReport, Store

PACKAGE = Path(__file__).resolve().parent


class RevenueRevisionCheck(Schema):
    period_end: date
    event_at: AwareDatetime | None = None
    fiscal_label: str | None = Field(default=None, min_length=1, max_length=90)
    original: RevisionQuote | None = None
    disclosure: RevisionQuote | None = None


class FullRevenueRevisionCheck(Schema):
    period_end: date
    event_at: AwareDatetime | None = None
    fiscal_label: str | None = Field(default=None, min_length=1, max_length=90)
    source_url: str = Field(min_length=8, max_length=2048)
    published_at: AwareDatetime
    obtained_at: AwareDatetime
    html: str = Field(min_length=1, max_length=2_000_000)


class ArchivedMemoGuidance(Schema):
    archive: Literal["guidance-table", "guidance-ytd"]
    case_id: str = Field(min_length=1, max_length=80)


class MemoRequest(Schema):
    period_end: date | None = None
    baseline_revision: int | None = Field(default=None, ge=1)
    quotes: RevenueRevisionCheck | None = None
    filing: FullRevenueRevisionCheck | None = None
    cross_page: ArchivedMemoGuidance | None = None

    @model_validator(mode="after")
    def one_preview(self):
        if self.quotes and self.filing:
            raise ValueError("引文和完整公告只可選一種輸入。")
        preview = self.quotes or self.filing
        if preview and self.period_end and preview.period_end != self.period_end:
            raise ValueError("指引財季須與修正稿一致。")
        return self


@lru_cache
def default_store():
    return Store(os.getenv("RESEARCH_DB", "output/research.sqlite3"))


def apply_search_defaults(event):
    mode = os.getenv("RESEARCH_SEARCH_MODE", "off")
    if mode == "off" or "search_mode" in event.model_fields_set:
        return event
    domains = event.search_domains or [
        domain.strip()
        for domain in os.getenv("RESEARCH_SEARCH_DOMAINS", "sec.gov").split(",")
        if domain.strip()
    ]
    return Event.model_validate({
        **event.model_dump(), "search_mode": mode, "search_domains": domains,
    })


def create_app(store=None, adapter=None):
    @asynccontextmanager
    async def lifespan(app):
        """While the service runs, look up what the saved briefs said would be known by now."""
        stop = Signal()
        if os.getenv("RESEARCH_AUTO_CHECKS", "on") != "off" and os.getenv("RESEARCH_MODE") == "codex":
            Thread(target=brief_checks.watch, args=(storage, generator, stop), daemon=True).start()
        yield
        stop.set()

    app = FastAPI(title="事件驅動交易假說研究系統", lifespan=lifespan)
    app.mount("/workbench-assets", StaticFiles(directory=PACKAGE / "web"), name="workbench-assets")

    def storage():
        return store if store is not None else default_store()

    def generator():
        try:
            return adapter if adapter is not None else configured_adapter()
        except ValueError as exc:
            raise AdapterError(str(exc)) from exc

    @app.exception_handler(MissingReport)
    async def missing(request: Request, exc: MissingReport):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(AdapterError)
    async def adapter_failure(request: Request, exc: AdapterError):
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    @app.exception_handler(EarningsError)
    async def earnings_validation(request: Request, exc: EarningsError):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.get("/", include_in_schema=False)
    def workbench():
        return FileResponse(PACKAGE / "web" / "index.html")

    app.post(news_v17_api.PATH, tags=["Hypogen Core"])(news_v17_api.forecast)
    app.post(news_v18_api.PATH, tags=["Hypogen Core"])(news_v18_api.forecast)
    app.post(news_v19_api.PATH, tags=["Hypogen Core"])(news_v19_api.forecast)
    app.post(news_v16_api.PATH, tags=["Hypogen Core"])(news_v16_api.forecast)
    app.post(news_v15_api.PATH, tags=["Hypogen Core"])(news_v15_api.forecast)
    app.post(news_v14_api.PATH, tags=["Hypogen Core"])(news_v14_api.forecast)
    app.post(news_v13.PATH, tags=["Hypogen Core"])(news_v13.forecast)
    app.post(news_v12.PATH, tags=["Hypogen Core"])(news_v12.forecast)
    app.post(news_v11.PATH, tags=["Hypogen Core"])(news_v11.forecast)
    app.post(news_v10.PATH, tags=["Hypogen Core"])(news_v10.forecast)
    app.post(news_v9.PATH, tags=["Hypogen Core"])(news_v9.forecast)
    app.post(news_v8.PATH, tags=["Hypogen Core"])(news_v8.forecast)
    app.post(news_v7.PATH, tags=["Hypogen Core"])(news_v7.prepare)
    app.post(news_v6.PATH, tags=["Hypogen Core"])(news_v6.packet)
    app.post(news_v5.PATH, tags=["Hypogen Core"])(news_v5.arbitrate)
    app.post(news_v4.PATH, tags=["Hypogen Core"])(news_v4.rank)
    app.post(news_gap.MECHANISM_PATH, tags=["Hypogen Core"])(news_gap.mechanism_endpoint)
    app.post(news_gap.DIAGNOSTIC_PATH, tags=["Hypogen Core"])(news_gap.diagnostic_endpoint)
    app.post(news_gap.PATH, tags=["Hypogen Core"])(news_gap.endpoint)
    app.post(analyst_core.reaction.PATH, tags=["Hypogen Core"])(analyst_core.reaction.endpoint)
    app.post(analyst_followup.PATH, tags=["Hypogen Core"])(analyst_followup.endpoint)
    app.post(analyst_core.PATH, tags=["Hypogen Core"])(analyst_core.endpoint)
    app.include_router(tw_workbench.router)
    app.include_router(driver_lab.router)

    @app.get("/workbench/tw-earnings", include_in_schema=False)
    def tw_earnings_workbench():
        return FileResponse(PACKAGE / "web" / "tw-earnings.html")

    @app.get("/workbench/analyst-numbers", include_in_schema=False)
    def analyst_numbers_workbench():
        return FileResponse(PACKAGE / "web" / "analyst-numbers.html")

    @app.get("/workbench/analyst-v2", include_in_schema=False)
    def analyst_v2_workbench():
        return FileResponse(PACKAGE / "web" / "analyst-v2.html")

    @app.get("/workbench/config", include_in_schema=False)
    def workbench_config(engine=Depends(generator)):
        return {
            "mode": engine.identity["mode"], "model": engine.identity.get("model"),
            "token_efficiency": engine.identity.get("token_efficiency", "off"),
            "search_default": os.getenv("RESEARCH_SEARCH_MODE", "off"),
            "generation": ("v" + str(engine.identity["prompt_version"])
                           if engine.identity.get("prompt_version") in (12, 16, 17, 18, 19, 20) else None),
        }

    @app.get("/workbench/examples/{name}", include_in_schema=False)
    def workbench_example(name: str):
        if name not in {"asml-q3", "asml-earnings", "nvidia-h20", "intel-high-na"}:
            raise HTTPException(status_code=404, detail="找不到示範事件")
        return FileResponse(PACKAGE / "examples" / f"{name}.json", media_type="application/json")

    @app.post("/events/auto")
    def auto_create(payload: AutoInput, generation: Literal["v18", "v19", "v20"] | None = None,
                    db=Depends(storage), engine=Depends(generator)):
        """Search only when a V20 caller explicitly opts public text into targeted discovery."""
        try:
            default = {19: "v19", 20: "v20"}.get(getattr(engine, "prompt_version", None), "v18")
            selected = with_generation(engine, generation or default)
            if payload.economic_selection and selected.prompt_version != 20:
                raise ValueError("損益選題須使用 V20。")
            if payload.industry and selected.prompt_version == 20:
                raise ValueError("V20 已提供供應鏈探索。獨立的產業關係選項適用於 V18 和 V19。")
            if payload.public_domains and selected.prompt_version != 20:
                raise ValueError("指定公開補查網域需要 V20。")
            event = to_event(payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if payload.public_domains:
            return db.create(event, selected, live_now=True, baseline_event_at=payload.baseline_event_at)
        return db.create(event, selected, baseline_event_at=payload.baseline_event_at)

    @app.get("/workbench/briefs", include_in_schema=False)
    def briefs_workbench():
        return FileResponse(PACKAGE / "web" / "briefs.html")

    @app.post("/briefs", status_code=202)
    def start_brief(payload: briefs.BriefInput, background: BackgroundTasks, db=Depends(storage), engine=Depends(generator)):
        """Ask for one long brief on a live event. It is written in the background and saved."""
        row, new = briefs.start(db, payload, engine)
        if new:
            background.add_task(briefs.run, db, row["id"], engine)
        return row

    @app.get("/briefs")
    def list_briefs(limit: int = Query(default=100, ge=1, le=500), db=Depends(storage)):
        return {"briefs": briefs.listing(db, limit)}

    @app.get("/briefs/{id}")
    def read_brief(id: str, db=Depends(storage)):
        return briefs.read(db, id)

    @app.post("/briefs/{id}/checks", status_code=202)
    def check_brief(id: str, background: BackgroundTasks, db=Depends(storage), engine=Depends(generator)):
        """Note what the brief says to look at later if that has not been done, or look up what is due by now."""
        row = briefs.read(db, id)
        background.add_task(briefs.follow_up, db, id, engine)
        return row

    @app.post("/events/deep", deprecated=True)
    def deep_create(payload: DeepInput, engine=Depends(generator)):
        """The older pipeline, kept for comparison. ``POST /briefs`` won all twelve events of a blind test against it.

        One uncapped brief. Unsupported figures are annotated, never a reason to drop it. Not stored.
        With ``public_domains`` the public text is first sent through the three collection rounds.
        With a ``ticker``, or one printed in a public text, the issuer's latest SEC report adds revenue
        by product and segment. For Taiwanese companies, found by their code or by the collection, the
        official tables add monthly revenue, the share count, and margins and earnings per share of the
        year so far. With ``public_domains`` the draft's own gaps are then searched for and the brief is
        written again. That search also asks for the latest quarter alone if the first Taiwanese company
        has a report in the tables. A file that neither search could read is listed, and is evidence only
        for what its title states. Last, every passage with a figure is checked against the evidence and
        the worked-out estimates. ``refine: false`` skips the rewrite and this check. None of these steps
        can stop the brief.
        """
        from . import deep_brief, product_revenue, tw_open_data
        from .research import build_context
        try:
            if not hasattr(engine, "_generate"):
                raise ValueError("長篇假說需要 codex 或 live 模式。")
            if payload.industry and payload.public_domains:
                raise ValueError("長篇假說的資料蒐集已含供應鏈，不需另開產業關係選項。")
            event = to_event(payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        search = None
        if payload.public_domains:
            from .supply_search import enrich
            # A failed or unavailable search still leaves a brief; its status is in the answer.
            event, search = enrich(storage(), event, engine, live_now=True, undated=True)
        ticker, filings, taiwan, live = payload.ticker, None, None, payload.as_of is None
        public = payload.public_domains or payload.url
        if public or tw_open_data.is_code(ticker):
            met = [company for done in (search or {}).get("rounds", ()) for company in done.get("taiwan_companies", ())]
            event, taiwan = tw_open_data.enrich(event, ticker, met, tw_open_data.reader(), live=live)
        ticker = None if tw_open_data.is_code(ticker) else ticker
        if not ticker and public:
            ticker = product_revenue.find_ticker(payload.text or " ".join(t for d in event.documents for t in d.paragraphs.values()))
        if ticker or (payload.public_domains and not taiwan):
            event, filings = product_revenue.enrich(event, ticker, product_revenue.reader(), live=live)
        out = deep_brief.generate(build_context(event), engine, search=search, filings=filings, taiwan=taiwan)
        if payload.refine:
            from .brief_refine import refine
            out = refine(event, out, engine)
        return out

    @app.post("/events")
    def create(event: Event, generation: Literal["v12", "v16", "v17", "v18", "v19", "v20"] | None = None,
               db=Depends(storage), engine=Depends(generator)):
        try:
            selected = with_generation(engine, generation)
            if selected.identity.get("prompt_version") != 20:
                event = apply_search_defaults(event)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail="搜尋預設值無效，請檢查模式與來源網域") from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if event.economic_selection and getattr(selected, "prompt_version", None) != 20:
            raise HTTPException(status_code=422, detail="損益選題須使用 V20。")
        if event.industry and getattr(selected, "prompt_version", None) not in (18, 19):
            raise HTTPException(status_code=422, detail="產業關係探索須使用 V18 或 V19。")
        return db.create(event, selected)

    @app.get("/runs/{id}")
    def run(id: str, db=Depends(storage)):
        return db.run(id)

    @app.get("/reports")
    def find_reports(query: str = Query(default="", max_length=120),
                     limit: int = Query(default=10, ge=1, le=30), db=Depends(storage)):
        return {"reports": db.find_reports(query, limit)}

    @app.get("/reports/{id}/revisions/{v}")
    def revision(id: str, v: int, db=Depends(storage)):
        return db.revision(id, v)

    @app.get("/reports/{id}/revisions/{v}/observations")
    def observation_status(id: str, v: int, db=Depends(storage)):
        return observations.status(db, db.revision(id, v))

    @app.post("/reports/{id}/revisions/{v}/observations")
    def record_observation(id: str, v: int, body: observations.Observation, db=Depends(storage)):
        return observations.record(db, db.revision(id, v), body)

    @app.post("/reports/{id}/revisions/{v}/hypothesis-review")
    def review_hypotheses(id: str, v: int, body: ReviewRequest, db=Depends(storage)):
        report = db.revision(id, v)
        generate = getattr(generator(), "_generate", None) if body.rounds else None
        return review(report, body.rounds, generate)

    def joint_result(db, id, v, action=None, version=None):
        try:
            return session_view(db, id, v, action, version)
        except Conflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/reports/{id}/revisions/{v}/joint")
    def joint_status(id: str, v: int, version: int | None = Query(None, ge=1), db=Depends(storage)):
        return joint_result(db, id, v, version=version)

    @app.post("/reports/{id}/revisions/{v}/joint/plan")
    def joint_plan(id: str, v: int, body: Start, db=Depends(storage)):
        return joint_result(db, id, v, body)

    @app.post("/reports/{id}/revisions/{v}/joint/regenerate")
    def joint_regenerate(id: str, v: int, body: Regenerate, db=Depends(storage), engine=Depends(generator)):
        try:
            return regenerate(db, id, v, body, engine)
        except Conflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/reports/{id}/revisions/{v}/joint/observe")
    def joint_observe(id: str, v: int, body: Record, db=Depends(storage)):
        return joint_result(db, id, v, body)

    @app.get("/reports/{id}/revisions/{v}/hypothesis-tree")
    def hypothesis_tree(id: str, v: int, db=Depends(storage)):
        return db.hypothesis_tree(id, v)

    @app.post("/reports/{id}/revisions/{v}/hypothesis-tree")
    def extend_hypothesis_tree(id: str, v: int, question: TreeQuestion,
                               db=Depends(storage), engine=Depends(generator)):
        return db.extend_hypothesis_tree(id, v, question, engine)

    @app.post("/reports/{id}/revisions/{v}/hypothesis-tree/suggestion")
    def suggest_hypothesis_question(id: str, v: int, body: SuggestionRequest,
                                    db=Depends(storage), engine=Depends(generator)):
        return db.suggest_hypothesis_question(id, v, body.parent_id, engine)

    @app.get("/reports/{id}/revisions/{v}/hypothesis-tree/automation")
    def get_hypothesis_automation(id: str, v: int, run_id: str | None = Query(default=None, max_length=80),
                                  db=Depends(storage)):
        return {"automation": get_run(db, id, v, run_id), "search_domains": db.search_domains(id)}

    @app.post("/reports/{id}/revisions/{v}/hypothesis-tree/automation", status_code=202)
    def start_hypothesis_automation(id: str, v: int, body: AutomationRequest, background: BackgroundTasks,
                                    db=Depends(storage), engine=Depends(generator)):
        try:
            state, created = start_run(db, id, v, body, engine)
        except AutomationConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if created:
            background.add_task(execute_run, db, engine, id, v, state["run_id"])
        return {"automation": state}

    @app.get("/reports/{id}/revisions/{v}/earnings")
    def earnings_status(id: str, v: int, db=Depends(storage)):
        return db.earnings_status(id, v)

    @app.post("/reports/{id}/revisions/{v}/earnings/revision-check")
    def revenue_revision_check(id: str, v: int, body: RevenueRevisionCheck, db=Depends(storage)):
        return db.revenue_revision_check(id, v, body)

    @app.post("/reports/{id}/revisions/{v}/earnings/full-revision-check")
    def full_revenue_revision_check(id: str, v: int, body: FullRevenueRevisionCheck,
                                    db=Depends(storage), engine=Depends(generator)):
        return db.full_revenue_revision_check(id, v, body, engine)

    @app.post("/reports/{id}/earnings/branches")
    def earnings_branch(id: str, body: EarningsBranch, db=Depends(storage)):
        return db.earnings_branch(id, body)

    @app.post("/reports/{id}/earnings/consensus")
    def earnings_consensus(id: str, body: ConsensusImport, db=Depends(storage)):
        return db.earnings_consensus(id, body)

    unified_path = "/reports/{id}/revisions/{v}/forecast-translation/unified"

    @app.get(unified_path)
    def unified_view(id: str, v: int, db=Depends(storage)):
        return unified_session.view(db, id, v)

    @app.get(unified_path + "/calibration")
    def adaptive_calibration_summary(id: str, v: int, db=Depends(storage)):
        return adaptive_calibration.summary(db, id, v)

    @app.post(unified_path + "/receipts/generate")
    def receipt_generate(id: str, v: int, body: receipt_inquiry.Generate,
                         db: Annotated[Store, Depends(storage)], engine: Annotated[object, Depends(generator)]):
        return receipt_generation_v2.generate(db.revision(id, v), engine)

    @app.post(unified_path + "/receipts/preview")
    def receipt_preview(id: str, v: int, body: receipt_alternatives.Candidates, db: Annotated[Store, Depends(storage)]):
        receipt_inquiry.compile_rules(contrast.event_body(db.revision(id, v)), body)
        return {"proposal": body.model_dump(), "clarification": receipt_alternatives.specific_question(body)}

    @app.post(unified_path + "/receipts/expand")
    def receipt_expand(id: str, v: int, body: receipt_inquiry.Proposal,
                       db: Annotated[Store, Depends(storage)], engine: Annotated[object, Depends(generator)]):
        return receipt_alternatives.extend(db.revision(id, v), body, engine)

    @app.post(unified_path + "/receipts/discover")
    def receipt_discover(id: str, v: int, body: receipt_alternatives.Candidates, db: Annotated[Store, Depends(storage)]):
        return receipt_discovery.audit(db.revision(id, v), body)

    @app.post(unified_path + "/receipts/guided")
    def receipt_guided(id: str, v: int, body: receipt_inquiry.Proposal,
                       db: Annotated[Store, Depends(storage)], engine: Annotated[object, Depends(generator)]):
        return receipt_discovery.guided(db.revision(id, v), body, engine)

    @app.post(unified_path + "/receipts/hybrid")
    def receipt_hybrid_expand(id: str, v: int, body: receipt_inquiry.Proposal,
                              db: Annotated[Store, Depends(storage)], engine: Annotated[object, Depends(generator)]):
        return receipt_hybrid.extend(db.revision(id, v), body, engine)

    @app.post(unified_path + "/receipts/double")
    def receipt_double_expand(id: str, v: int, body: receipt_inquiry.Proposal,
                              db: Annotated[Store, Depends(storage)], engine: Annotated[object, Depends(generator)]):
        return receipt_hybrid.extend(db.revision(id, v), body, engine, guided=False)

    @app.post(unified_path + "/receipts/preflight")
    def receipt_preflight_check(id: str, v: int, body: receipt_preflight.Check, db: Annotated[Store, Depends(storage)]):
        return receipt_preflight.inspect(db.revision(id, v), body)

    @app.post(unified_path + "/receipts/discriminate")
    def receipt_discriminate(id: str, v: int, body: receipt_challenge.Request, db: Annotated[Store, Depends(storage)]):
        return receipt_challenge.inspect(db.revision(id, v), body)

    @app.post(unified_path + "/receipts/stress")
    def receipt_stress_test(id: str, v: int, body: receipt_challenge.Request, db: Annotated[Store, Depends(storage)]):
        return receipt_stress.inspect(db.revision(id, v), body)

    @app.post(unified_path + "/receipts/probe")
    def receipt_probe_bill(id: str, v: int, body: receipt_challenge.Request, db: Annotated[Store, Depends(storage)]):
        return receipt_recheck.plan(db.revision(id, v), body)

    @app.post(unified_path + "/receipts/recheck")
    def receipt_recheck_bill(id: str, v: int, body: receipt_recheck.Request, db: Annotated[Store, Depends(storage)]):
        result = receipt_recheck.inspect(db.revision(id, v), body)
        result["remaining_difference"] = receipt_induction.remaining_difference(body.session, result["proposals"])
        return result

    @app.post(unified_path + "/receipts/rival")
    def receipt_rival_example(id: str, v: int, body: receipt_probe.Joint,
                              db: Annotated[Store, Depends(storage)], expand: bool = False):
        return receipt_rival.inspect(db.revision(id, v), body, expand=expand)

    @app.post(unified_path + "/receipts/synthesize")
    def receipt_synthesize(id: str, v: int, body: receipt_induction.Evidence | receipt_induction.Recovery,
                           db: Annotated[Store, Depends(storage)],
                           strategy: Literal["classic", "composition"] = "classic"):
        return receipt_induction.inspect(db.revision(id, v), body, compose=strategy == "composition")

    @app.post(unified_path + "/receipts/rebuild")
    def receipt_rebuild_candidates(id: str, v: int, body: receipt_probe.Joint | receipt_rebuild.Request, db: Annotated[Store, Depends(storage)]):
        report = db.revision(id, v)
        if isinstance(body, receipt_probe.Joint):
            return receipt_probe.rebuild(report, body)
        return receipt_rebuild.inspect(report, body)

    @app.post(unified_path + "/receipts/rebuild/check")
    def receipt_check_rebuilt(id: str, v: int, body: receipt_free_rebuild.Manual, db: Annotated[Store, Depends(storage)]):
        return receipt_free_rebuild.check(db.revision(id, v), body)

    @app.post(unified_path + "/receipts/rebuild/generate")
    def receipt_generate_rebuilt(id: str, v: int, body: receipt_free_rebuild.Generate, db: Annotated[Store, Depends(storage)],
                                 engine: Annotated[object, Depends(generator)]):
        return receipt_free_rebuild.generate(db.revision(id, v), body, engine)

    @app.post(unified_path + "/receipts/plan")
    def receipt_plan(id: str, v: int, body: receipt_alternatives.Inquiry, db: Annotated[Store, Depends(storage)]):
        return receipt_clarification.plan(db.revision(id, v), body)

    @app.post(unified_path + "/compiler")
    def compiler_generate(id: str, v: int, body: mechanism_compiler.Generate,
                          db: Annotated[Store, Depends(storage)], engine: Annotated[object, Depends(generator)]):
        return unified_session.generate(db, id, v, engine, body)

    @app.post(unified_path + "/compiler/manual")
    def compiler_manual(id: str, v: int, body: mechanism_compiler.Program, db: Annotated[Store, Depends(storage)]):
        return unified_session.generate(db, id, v, None, body)

    @app.post(unified_path + "/compiler/compute")
    def compiler_compute(id: str, v: int, body: mechanism_compiler.Calculate, db: Annotated[Store, Depends(storage)]):
        return unified_session.compute_program(db, id, v, body)

    @app.post(unified_path + "/settlement")
    def settlement_generate(id: str, v: int, body: settlement.Generate, db: Annotated[Store, Depends(storage)]):
        return unified_session.generate(db, id, v, None, body)

    @app.post(unified_path + "/settlement/compute")
    def settlement_compute(id: str, v: int, body: settlement_math.Worksheet, db: Annotated[Store, Depends(storage)]):
        return settlement_math.compute(db.revision(id, v), body)

    @app.post(unified_path + "/focus")
    def focus_generate(id: str, v: int, body: economic_focus.Generate, db=Depends(storage), engine=Depends(generator)):
        return unified_session.generate(db, id, v, engine, body)

    @app.post(unified_path + "/adaptive")
    def adaptive_generate(id: str, v: int, body: adaptive_selection.Generate, db=Depends(storage), engine=Depends(generator)):
        return unified_session.generate(db, id, v, engine, body)

    @app.post(unified_path + "/generate")
    def unified_generate(id: str, v: int, body: unified_pool.Generate, db=Depends(storage), engine=Depends(generator)):
        return unified_session.generate(db, id, v, engine, body)

    @app.post(unified_path + "/preview")
    def unified_preview(id: str, v: int, body: unified_session.Start, db=Depends(storage)):
        return unified_session.start(db, id, v, body, preview=True)

    @app.post(unified_path + "/start")
    def unified_start(id: str, v: int, body: unified_session.Start, db=Depends(storage)):
        return unified_session.start(db, id, v, body)

    @app.post(unified_path + "/{key}/observe")
    def unified_observe(id: str, v: int, key: str, body: unified_session.Check, db=Depends(storage)):
        try:
            return unified_session.observe(db, id, v, key, body)
        except unified_session.Stale as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    contrast_path = "/reports/{id}/revisions/{v}/forecast-translation/contrast"

    @app.get(contrast_path)
    def contrast_view(id: str, v: int, db=Depends(storage)):
        return contrast_session.view(db, id, v)

    @app.post(contrast_path + "/discover")
    def event_discover(id: str, v: int, body: mechanism_discovery.Request, db=Depends(storage), engine=Depends(generator)):
        return mechanism_discovery.generate(db.revision(id, v), engine)

    @app.post(contrast_path + "/generate")
    def contrast_generate(id: str, v: int, body: causal_graph.Generate, db=Depends(storage), engine=Depends(generator)):
        report = db.revision(id, v)
        return contrast.generate(report, causal_graph.original(report, body.card_id), engine)

    @app.post(contrast_path + "/preview")
    def contrast_preview(id: str, v: int, body: contrast.Plan, db=Depends(storage)):
        return contrast.preview(db.revision(id, v), body)

    @app.post(contrast_path + "/register")
    def contrast_register(id: str, v: int, body: contrast.Plan, db=Depends(storage)):
        return contrast_session.register(db, id, v, body)

    @app.post(contrast_path + "/{key}/resolve")
    def contrast_resolve(id: str, v: int, key: str, body: contrast.Observation, db=Depends(storage)):
        return contrast_session.resolve(db, id, v, key, body)

    causal_path = "/reports/{id}/revisions/{v}/forecast-translation/causal"

    @app.get(causal_path)
    def causal_view(id: str, v: int, db=Depends(storage)):
        return causal_session.view(db, id, v)

    @app.post(causal_path + "/generate")
    def causal_generate(id: str, v: int, body: causal_graph.Generate, db=Depends(storage), engine=Depends(generator)):
        report = db.revision(id, v)
        return causal_graph.generate(report, causal_graph.original(report, body.card_id), engine)

    @app.post(causal_path + "/route")
    def causal_route(id: str, v: int, body: hypothesis_route.Route, db=Depends(storage)):
        try:
            return hypothesis_route.route(db, id, v, body)
        except causal_session.Stale as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post(causal_path + "/preview")
    def causal_preview(id: str, v: int, body: causal_model.Plan, db=Depends(storage)):
        causal_session.checked(db, id, v, body)
        return causal_model.evaluate(body)

    @app.post(causal_path + "/register")
    def causal_register(id: str, v: int, body: causal_model.Plan, db=Depends(storage)):
        return causal_session.register(db, id, v, body)

    @app.post(causal_path + "/{key}/update")
    def causal_update(id: str, v: int, key: str, body: causal_session.Update, db=Depends(storage)):
        try:
            return causal_session.update(db, id, v, key, body)
        except causal_session.Stale as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post(causal_path + "/{key}/lookup")
    def causal_lookup(id: str, v: int, key: str, body: causal_session.Lookup, db=Depends(storage), engine=Depends(generator)):
        return causal_session.lookup(db, id, v, key, body, engine)

    history_path = causal_path + "/history"

    @app.get(history_path)
    def historical_records(id: str, v: int, db=Depends(storage)):
        return {"records": list(historical_session.records(db, id, v).values())}

    @app.post(history_path + "/preview")
    def historical_preview(id: str, v: int, body: historical_session.Inputs, db=Depends(storage)):
        return historical_session.preview(db, id, v, body)

    @app.post(history_path + "/register")
    def historical_register(id: str, v: int, body: historical_session.Freeze, db=Depends(storage)):
        return historical_session.register(db, id, v, body)

    @app.get(history_path + "/{key}/verify")
    def historical_verify(id: str, v: int, key: str, db=Depends(storage)):
        return historical_session.verify(db, id, v, key)

    @app.post(history_path + "/{key}/resolve")
    def historical_resolve(id: str, v: int, key: str, body: active_forecast.Snapshot, db=Depends(storage)):
        return historical_session.settle(db, id, v, key, body)

    active_path = "/reports/{id}/revisions/{v}/forecast-translation/active"

    @app.get(active_path)
    def active_plan(id: str, v: int, db=Depends(storage)):
        return {**active_forecast.plan(db.revision(id, v)),
                "records": list(active_forecast.records(db, id, v).values()),
                "live_lookup": db.event(id).search_mode == "live"}

    @app.post(active_path + "/preview")
    def active_preview(id: str, v: int, body: active_forecast.Request, db=Depends(storage)):
        return active_forecast.preview(db.revision(id, v), body)

    @app.post(active_path + "/allocate")
    def active_allocate(id: str, v: int, body: hypothesis_route.Allocation, db=Depends(storage)):
        report = db.revision(id, v)
        return hypothesis_route.allocate(report, body)

    @app.post(active_path + "/lookup")
    def active_lookup(id: str, v: int, body: active_forecast.Lookup, db=Depends(storage), engine=Depends(generator)):
        return active_forecast.lookup(db, id, v, body, engine)

    @app.post(active_path + "/register")
    def active_register(id: str, v: int, body: active_forecast.Request, db=Depends(storage)):
        return active_forecast.freeze(db, id, v, body)

    @app.post(active_path + "/{key}/resolve")
    def active_resolve(id: str, v: int, key: str, body: active_forecast.Snapshot, db=Depends(storage)):
        return active_forecast.settle(db, id, v, key, body)

    @app.post("/reports/{id}/revisions/{v}/forecast-translation/baselines")
    def import_baselines(id: str, v: int, body: earnings_baseline.ImportBook, db=Depends(storage)):
        return earnings_baseline.import_book(db, id, v, body)

    @app.get("/reports/{id}/revisions/{v}/forecast-translation")
    def translation_cards(id: str, v: int, db=Depends(storage)):
        return forecast_translation.view(db.revision(id, v))

    @app.get("/reports/{id}/revisions/{v}/forecast-translation.xlsx")
    def translation_export(id: str, v: int, db=Depends(storage)):
        from .forecast_export import workbook as forecast_book
        content = forecast_book(db.revision(id, v), db.earnings_status(id, v)["forecasts"],
                                list(active_forecast.records(db, id, v).values()),
                                list(causal_session.records(db, id, v).values()),
                                list(historical_session.records(db, id, v).values()))
        return Response(content, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="hypogen-forecasts-v{v}.xlsx"'})

    @app.post("/reports/{id}/revisions/{v}/forecast-translation/preview")
    def translation_preview(id: str, v: int, body: forecast_translation.Translation, db=Depends(storage)):
        return forecast_translation.preview(db.revision(id, v), body)

    @app.post("/reports/{id}/revisions/{v}/forecast-translation/register")
    def translation_register(id: str, v: int, body: forecast_translation.Freeze, db=Depends(storage)):
        return forecast_translation.register(db, id, v, body)

    @app.post("/reports/{id}/revisions/{v}/forecasts")
    def register_forecast(id: str, v: int, body: ForecastRegistration, db=Depends(storage)):
        return db.register_forecast(id, v, body)

    @app.post("/reports/{id}/revisions/{v}/forecasts/{forecast_id}/resolve")
    def resolve_forecast(id: str, v: int, forecast_id: str, body: ForecastResolution, db=Depends(storage)):
        return db.forecast_resolution(id, v, forecast_id, body)

    @app.post("/reports/{id}/revisions/{v}/reviews")
    def research_review(id: str, v: int, body: ResearchReview, db=Depends(storage)):
        return db.research_review(id, v, body)

    notes_path = "/reports/{id}/revisions/{v}/analyst-notes"

    @app.post(notes_path)
    def note_draft(id: str, v: int, body: analyst_note.Request, request: Request, db=Depends(storage)):
        actor = identity(request.headers.get("authorization"))
        if actor and actor["role"] != "author":
            raise HTTPException(403, "研報須由作者身分建立。")
        report = db.revision(id, v)
        note = analyst_note.build(report, body, generator() if body.use_model else None)
        return freeze(db, note, actor, kind="analyst_note")

    @app.get(notes_path)
    def note_index(id: str, v: int, db=Depends(storage)):
        db.revision(id, v)
        with db.connection() as conn:
            rows = conn.execute("""
                SELECT action_key, recorded_at, json_extract(payload, '$.focus'), json_extract(payload, '$.headline')
                FROM earnings_log WHERE report_id=? AND revision=? AND kind='analyst_note'
                ORDER BY rowid DESC LIMIT 50
            """, (id, v)).fetchall()
        return {"notes": [{"memo_id": key, "created_at": at, "focus": focus, "headline": headline}
                          for key, at, focus, headline in rows]}

    @app.get(notes_path + "/{note_id}")
    def note_get(id: str, v: int, note_id: str, db=Depends(storage)):
        return load(db, id, v, note_id, kind="analyst_note")

    @app.post(notes_path + "/{note_id}/signoffs")
    def note_sign(id: str, v: int, note_id: str, body: MemoSignoff, request: Request, db=Depends(storage)):
        return sign(db, id, v, note_id, body, identity(request.headers.get("authorization"), required=True),
                    kind="analyst_note")

    @app.get(notes_path + "/{note_id}/exports/html")
    def note_document(id: str, v: int, note_id: str, db=Depends(storage)):
        record = load(db, id, v, note_id, kind="analyst_note")
        return Response(analyst_export.document(record), media_type="text/html", headers={
            "Content-Security-Policy": analyst_export.CSP, "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer", "Cache-Control": "no-store",
        })

    coverage_storage = Depends(storage)
    coverage_path = notes_path + "/{note_id}/coverage"

    @app.post("/analyst-coverage/releases")
    def coverage_receive(body: analyst_coverage.Import, db=coverage_storage):
        return analyst_coverage.receive(db, body)

    @app.get(coverage_path + "/history")
    def coverage_history(id: str, v: int, note_id: str, mode: analyst_coverage.Mode = "live",
                         as_of: AwareDatetime | None = None, db=coverage_storage):
        return analyst_coverage.related(db, id, v, note_id, mode, as_of)

    @app.get(coverage_path)
    def note_coverage(id: str, v: int, note_id: str, mode: analyst_coverage.View = "live",
                      as_of: AwareDatetime | None = None, db=coverage_storage):
        return analyst_coverage.build(db, id, v, note_id, mode, as_of)

    @app.get(coverage_path + "/exports/html")
    def note_coverage_document(id: str, v: int, note_id: str, mode: analyst_coverage.View = "live",
                               as_of: AwareDatetime | None = None, db=coverage_storage):
        data = analyst_coverage.build(db, id, v, note_id, mode, as_of)
        return Response(coverage_export.document(data), media_type="text/html", headers={
            "Content-Security-Policy": analyst_export.CSP, "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer", "Cache-Control": "no-store",
        })

    @app.post(coverage_path + "/releases")
    def note_release(id: str, v: int, note_id: str, body: analyst_coverage.Import, db=coverage_storage):
        receipt = analyst_coverage.insert(db, id, v, note_id, body)
        return {"receipt": receipt, "coverage": analyst_coverage.build(db, id, v, note_id, body.mode)}

    @app.post(coverage_path + "/checks")
    def note_checks(id: str, v: int, note_id: str, body: analyst_coverage.Register, db=coverage_storage):
        return analyst_coverage.insert(db, id, v, note_id, body)

    @app.post("/reports/{id}/revisions/{v}/revision-memos")
    def memo_create(id: str, v: int, body: MemoRequest, request: Request, db=Depends(storage)):
        actor = identity(request.headers.get("authorization"))
        if actor and actor["role"] != "author":
            raise HTTPException(403, "修正稿須由作者身分建立。")
        report = db.revision(id, v)
        baseline = body.baseline_revision if body.baseline_revision is not None else report["parent_revision"]
        if baseline and baseline > v:
            raise EarningsError("舊估版次不得晚於現估。")
        prior = db.revision(id, baseline) if baseline and baseline != v else None
        if prior and prior["as_of"] != report["as_of"]:
            raise EarningsError("新舊版須使用相同點時快照。")
        preview_request = body.quotes or body.filing
        period = body.period_end or (preview_request.period_end if preview_request else None)
        if preview_request and preview_request.event_at:
            plan = (report.get("earnings") or {}).get("inputs", {})
            if not plan or preview_request.event_at != datetime.fromisoformat(plan["event_at"]):
                raise EarningsError("指引核對須沿用封存事件時間。")
        preview = None
        if body.filing:
            preview = db.full_revenue_revision_check(id, v, body.filing, generator())
        elif body.quotes:
            preview = db.revenue_revision_check(id, v, body.quotes)
        cross_page = body.cross_page.model_dump() if body.cross_page else None
        return freeze(db, build_memo(report, prior, period.isoformat() if period else None, preview, cross_page), actor)

    @app.get("/reports/{id}/revisions/{v}/revision-memos/{memo_id}")
    def memo_get(id: str, v: int, memo_id: str, db=Depends(storage)):
        result = load(db, id, v, memo_id)
        forecasts = [row for row in db.earnings_status(id, v)["forecasts"]
                     if row["key"]["period_end"] == result["memo"]["period_end"]]
        return {**result, "outcomes": {purpose: {
            "registered": sum(row["purpose"] == purpose for row in forecasts),
            "reported": sum(row["purpose"] == purpose and (row["resolution"] or {}).get("outcome") in {"hit", "miss"}
                            for row in forecasts),
            "records": [row for row in forecasts if row["purpose"] == purpose],
        } for purpose in ("live", "historical_replay")}}

    @app.get("/reports/{id}/revisions/{v}/revision-memos/{memo_id}/exports/{kind}")
    def memo_export(id: str, v: int, memo_id: str, kind: Literal["html", "xlsx"], db=Depends(storage)):
        memo = load(db, id, v, memo_id)["memo"]
        if kind == "html":
            return Response(printable(memo), media_type="text/html", headers={
                "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
            })
        return Response(workbook(memo), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="{memo_id}.xlsx"'})

    @app.post("/reports/{id}/revisions/{v}/revision-memos/{memo_id}/signoffs")
    def memo_sign(id: str, v: int, memo_id: str, body: MemoSignoff, request: Request, db=Depends(storage)):
        return sign(db, id, v, memo_id, body, identity(request.headers.get("authorization"), required=True))

    @app.post("/reports/{id}/questions")
    def question(id: str, body: Question, db=Depends(storage), engine=Depends(generator)):
        try:
            return db.question(id, body, engine)
        except ValueError as exc:
            return JSONResponse(status_code=422, content={"detail": str(exc)})

    return app


app = create_app()

