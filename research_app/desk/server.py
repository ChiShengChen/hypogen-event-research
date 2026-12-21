"""Standalone team pilot. Authentication and input size checks precede parsing."""

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import Field, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .. import analyst_core, analyst_followup, news_gap, news_v4, news_v5, news_v6, news_v7, news_v8, news_v9, news_v10, news_v11, news_v12, news_v13, news_v14_api, news_v15_api, news_v16_api, news_v17_api, news_v18_api, news_v19_api
from ..schema import Schema
from . import intake
from .examples import (
    actual_example,
    example,
    integrated_example,
    reaction_example,
    strategy_example,
)
from .workflow import Actor, Decision, Failure, Ledger, Settlement, Submission, check_url, require

WEB = Path(__file__).resolve().parent / "web"
ROLES = ("analyst", "reviewer", "reader")
ALLOWED = {
    "www.wantgoo.com",
    "www.cbc.gov.tw",
    "ieknet.iek.org.tw",
    "www.ttet.com.tw",
    "tw.stock.yahoo.com",
    "money.udn.com",
    "histock.tw",
    "www.moneydj.com",
    "news.cnyes.com",
    "investor.tsmc.com",
    "pr.tsmc.com",
    "www.nanya.com",
    "www.umc.com",
    "www.mediatek.com",
    "www.auo.com",
    "www.mxic.com.tw",
    "www.twse.com.tw",
}


V10_DEMO_SOURCES = {
    "tw.stock.yahoo.com",
    "dimerco.com",
    "www.iata.org",
    "anuenews.cnyes.com",
    "financialfilings.com",
    "gfemobile.cnyes.com",
    "github.com",
    "histock.tw",
    "money.udn.com",
    "news.cnyes.com",
    "toalpha.tw",
    "webassets2.starlux-airlines.com",
    "www.evaair.com",
    "www.mediatek.com",
    "www.trendforce.com",
    "www.wantgoo.com",
}

V9_DEMO_SOURCES = {
    "blog.jesselin.com",
    "focustaiwan.tw",
    "strapi-assets.tigerairtw.com",
    "webassets2.starlux-airlines.com",
    "www.esunsec.com.tw",
    "www.pocket.tw",
    "6ix.com",
    "anuenews.cnyes.com",
    "blog.fugle.tw",
    "cms-externalcontent-prod.s3.ap-northeast-1.amazonaws.com",
    "ec.ltn.com.tw",
    "financialfilings.com",
    "finmoconf.diveinvest.net",
    "gfe-desktop.cnyes.com",
    "manuals.plus",
    "news.cnyes.com",
    "stockanalysis.com",
    "udn.com",
    "www.cna.com.tw",
    "www.evaair.com",
    "www.largan.com.tw",
    "www.marketscreener.com",
    "www.mediatek.com",
    "www.moneydj.com",
    "www.nanya.com",
    "www.quantatw.com",
    "www.roic.ai",
    "www.winbond.com",
    "www.wiwynn.com",
}


class Account(Schema):
    tenant: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,48}$")
    name: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,64}$")
    role: Literal["analyst", "reviewer", "reader"]
    key_hash: str = Field(pattern=r"^[a-f0-9]{64}$", repr=False)
    disabled: bool = Field(default=False, strict=True)


class Settings(Schema):
    accounts: list[Account] = Field(min_length=1, max_length=500)
    domains: dict[str, set[str]]
    v10_domains: dict[str, set[str]] = Field(default_factory=dict)
    v9_domains: dict[str, set[str]] = Field(default_factory=dict)
    audit_key: str = Field(pattern=r"^[a-f0-9]{64}$", repr=False)
    hosts: list[str] = Field(
        default_factory=lambda: ["127.0.0.1", "localhost"], min_length=1
    )

    @model_validator(mode="after")
    def check(self):
        if any("*" in host for host in self.hosts) or len(
            {x.key_hash for x in self.accounts}
        ) != len(self.accounts):
            raise ValueError("不可使用萬用主機或重複的使用者憑證。")
        if len({(x.tenant, x.name.casefold()) for x in self.accounts}) != len(
            self.accounts
        ):
            raise ValueError("同一工作區不可重複設定同一帳號。")
        if any(
            x.tenant not in self.domains or "example.org" in self.domains[x.tenant]
            for x in self.accounts
        ):
            raise ValueError("必須指定研究資料網域，示範網域不得用於正式資料。")
        return self


def initialize(folder):
    """Provision local evaluation accounts once. Do not print bearer credentials."""
    folder = Path(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    tokens = {role: secrets.token_urlsafe(32) for role in ROLES}
    cfg = {
        "audit_key": secrets.token_hex(32),
        "domains": {"pilot": sorted(ALLOWED)},
        "v10_domains": {"pilot": sorted(V10_DEMO_SOURCES - ALLOWED)},
        "v9_domains": {"pilot": sorted(V9_DEMO_SOURCES - ALLOWED)},
        "accounts": [
            {
                "name": r,
                "tenant": "pilot",
                "role": r,
                "key_hash": hashlib.sha256(token.encode()).hexdigest(),
            }
            for r, token in tokens.items()
        ],
    }
    for file, data in (("settings.json", cfg), ("onboarding.json", tokens)):
        with os.fdopen(
            os.open(folder / file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
        ) as handle:
            json.dump(data, handle, indent=2)


def _actor(auth, settings):
    if len(auth) != 1 or not auth[0].startswith("Bearer "):
        raise Failure(401, "請使用工作區憑證。")
    candidate = hashlib.sha256(auth[0][7:].encode()).hexdigest()
    found = None
    for a in settings.accounts:
        if hmac.compare_digest(a.key_hash, candidate) and not a.disabled:
            found = Actor(a.tenant, a.name, a.role)
    if found is None:
        raise Failure(401, "工作區憑證無效。")
    return found


def _user(request: Request):
    return request.state.actor


USER = Depends(_user)


def _error(code, msg):
    return JSONResponse({"detail": msg}, status_code=code)


def create_app(config: Settings, db_path):
    store = Ledger(db_path, bytes.fromhex(config.audit_key), config.domains)
    app = FastAPI(
        title="Hypogen Analyst Desk", docs_url=None, redoc_url=None, openapi_url=None
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=config.hosts)

    @app.middleware("http")
    async def boundary(request, call_next):
        try:
            if request.url.path not in (
                "/",
                "/desk.js",
                "/desk.css",
                "/favicon.svg",
                "/health",
            ):
                request.state.actor = _actor(
                    request.headers.getlist("authorization"), config
                )
            if request.method not in ("GET", "POST", "HEAD"):
                raise Failure(405, "方法不支援。")
            if request.method == "POST":
                size = request.headers.get("content-length", "")
                if (
                    not size.isdecimal()
                    or "transfer-encoding" in request.headers
                    or len(size) > 7
                    or int(size) > 262144
                ):
                    raise Failure(413, "請使用 256 KiB 以內的 JSON 文件。")
                if (
                    request.headers.get("content-type", "").split(";")[0].lower()
                    != "application/json"
                ):
                    raise Failure(415, "只接受 JSON。")
            response = await call_next(request)
        except Failure as exc:
            response = _error(exc.code, exc.message)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "X-Frame-Options": "DENY",
                "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            }
        )
        return response

    @app.exception_handler(Failure)
    async def expected(request, exc):
        return _error(exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        # Avoid echoing the packet, credentials or arbitrary user-controlled values.
        issue = exc.errors()[0]
        field = ".".join(
            str(x)
            for x in issue["loc"][:6]
            if isinstance(x, (str, int)) and str(x).isascii()
        )[:90]
        return _error(422, "資料驗證失敗，請核對 " + field + "。" + issue["msg"][:150])

    @app.exception_handler(ValueError)
    async def invalid_numbers(request, exc):
        return _error(422, "請核對財報、來源及口徑。" + str(exc)[:120])

    @app.exception_handler(sqlite3.OperationalError)
    async def busy(request, exc):
        return _error(503, "儲存服務暫時無法使用，請沿用原請求識別碼重試。")

    @app.get("/")
    def home():
        return FileResponse(WEB / "index.html")

    @app.get("/desk.js")
    def script():
        return FileResponse(WEB / "desk.js", media_type="text/javascript")

    @app.get("/desk.css")
    def styles():
        return FileResponse(WEB / "desk.css", media_type="text/css")

    @app.get("/favicon.svg")
    def icon():
        return FileResponse(WEB / "favicon.svg", media_type="image/svg+xml")

    @app.get("/health")
    def health():
        with store.transaction() as db:
            db.execute("SELECT seq FROM journal LIMIT 1").fetchone()
        return {"ok": True}

    @app.get("/api/me")
    def me(user=USER):
        return {
            "workspace": user.tenant,
            "name": user.name,
            "role": user.role,
            "domains": sorted(config.domains[user.tenant]),
        }

    @app.get("/api/sample")
    def sample():
        return {
            "submission": example(),
            "settlement": actual_example(),
            "strategy": strategy_example(),
            "integrated": integrated_example(),
            "reaction": reaction_example(),
        }

    @app.get("/api/intake/template")
    def template(user=USER):
        require(user, "analyst")
        return {"csv_text": intake.template()}

    @app.post("/api/intake")
    def reconcile(upload: intake.Upload, user=USER):
        require(user, "analyst")
        origin, data, _, proof = intake.convert(upload.csv_text)
        draft = Submission(
            origin=origin,
            data=data,
            request_id="csv-preview-only",
            intake_csv=upload.csv_text,
        )
        store._inputs(user, draft)
        return {
            "submission": draft.model_dump(
                mode="json", exclude={"request_id", "parent"}
            ),
            "audit": proof,
        }

    @app.get("/api/records")
    def records(
        user=USER,
        offset: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=100),
    ):
        return store.listing(user, limit, offset)

    @app.post("/api/records")
    def create(request: Request, payload: Submission, user=USER):
        require(user, "analyst")
        return store.create(user, payload, request.headers.get("x-preview-digest"))

    def check_analyst_request(payload, user):
        # Stateless comparisons stay subject to analyst roles and source policy.
        require(user, "analyst")
        data = payload.operating()
        url = data.packet.sales.brief.event.source
        origin = "example" if url.startswith("https://example.org/") else "research"
        sub = Submission(
            origin=origin,
            data=data,
            request_id="stateless-core-v1",
            catalog=payload.catalog,
            budget=payload.budget,
            pricing=payload.pricing,
            query_cost=payload.query_cost,
            research_options=payload.research_options,
        )
        store._inputs(user, sub)
        if market := payload.packet.market:
            store._validate_source(user, origin, market.source)
            if market.crosscheck:
                store._validate_source(user, origin, market.crosscheck)
        return origin

    @app.post(analyst_core.PATH)
    def core(payload: analyst_core.AnalystRequest, response: Response, user=USER):
        check_analyst_request(payload, user)
        return analyst_core.endpoint(payload, response)

    @app.post(news_v19_api.PATH)
    def news_shrink_scenarios(payload: news_v19_api.Request, response: Response, user=USER):
        require(user, "analyst")
        response.headers["Cache-Control"] = "no-store"
        return news_v19_api.forecast(payload)

    @app.post(news_v18_api.PATH)
    def news_joint_scenarios(payload: news_v18_api.Request, response: Response, user=USER):
        require(user, "analyst")
        response.headers["Cache-Control"] = "no-store"
        return news_v18_api.forecast(payload)

    @app.post(news_v17_api.PATH)
    def news_continuous_scenarios(payload: news_v17_api.Request, response: Response, user=USER):
        require(user, "analyst")
        response.headers["Cache-Control"] = "no-store"
        return news_v17_api.forecast(payload)

    @app.post(news_v16_api.PATH)
    def news_accounting_scenarios(payload: news_v16_api.Request, response: Response, user=USER):
        require(user, "analyst")
        response.headers["Cache-Control"] = "no-store"
        return news_v16_api.forecast(payload)

    @app.post(news_v15_api.PATH)
    def news_adaptive_evidence(payload: news_v15_api.Request, response: Response, user=USER):
        require(user, "analyst")
        response.headers["Cache-Control"] = "no-store"
        return news_v15_api.forecast(payload)

    @app.post(news_v14_api.PATH)
    def news_hybrid_distribution(payload: news_v14_api.Request, response: Response, user=USER):
        require(user, "analyst")
        response.headers["Cache-Control"] = "no-store"
        return news_v14_api.forecast(payload)

    @app.post(news_v13.PATH)
    def news_generated_distribution(payload: news_v13.Request, response: Response, user=USER):
        require(user, "analyst")
        response.headers["Cache-Control"] = "no-store"
        return news_v13.forecast(payload)

    @app.post(news_v12.PATH)
    def news_adaptive_distribution(payload: news_v12.Request, response: Response, user=USER):
        require(user, "analyst")
        response.headers["Cache-Control"] = "no-store"
        return news_v12.forecast(payload)

    @app.post(news_v11.PATH)
    def news_distribution(payload: news_v11.Request, response: Response, user=USER):
        require(user, "analyst")
        response.headers["Cache-Control"] = "no-store"
        return news_v11.forecast(payload)

    @app.post(news_v10.PATH)
    def news_outlook(payload: news_v10.Request, response: Response, user=USER):
        require(user, "analyst")
        allowed = config.domains[user.tenant] | config.v10_domains.get(user.tenant, set())
        for url in news_v10.sources(payload):
            check_url(url, allowed)
        response.headers["Cache-Control"] = "no-store"
        return news_v10.forecast(payload)

    @app.post(news_v9.PATH)
    def news_autonomous(payload: news_v9.Request, response: Response, user=USER):
        require(user, "analyst")
        allowed = config.domains[user.tenant] | config.v9_domains.get(user.tenant, set())
        for url in news_v9.sources(payload):
            check_url(url, allowed)
        response.headers["Cache-Control"] = "no-store"
        return news_v9.forecast(payload)

    @app.post(news_v8.PATH)
    def news_counterfactual(payload: news_v8.Request, response: Response, user=USER):
        require(user, "analyst")
        for obj in [*payload.panel.actors, *payload.panel.factors.values()]:
            for url in obj.sources:
                store._validate_source(user, "research", url)
        response.headers["Cache-Control"] = "no-store"
        return news_v8.forecast(payload)

    @app.post(news_v7.PATH)
    def open_news(payload: news_v7.OpenQuestion, response: Response, user=USER):
        for req in payload.universe:
            check_analyst_request(req, user)
        response.headers["Cache-Control"] = "no-store"
        return news_v7.prepare(payload)

    @app.post(news_v6.PATH)
    def news_semantic(payload: news_v6.Event, response: Response, user=USER):
        require(user, "analyst")
        for article in [payload.current, *payload.previous]:
            store._validate_source(user, "research", "https://news.cnyes.com/news/id/"+article.key)
        response.headers["Cache-Control"] = "no-store"
        return news_v6.packet(payload)

    @app.post(news_v5.PATH)
    def news_arbitration(payload: news_v5.Request, response: Response, user=USER):
        require(user, "analyst")
        store._validate_source(user, "research", payload.context.news.source)
        response.headers["Cache-Control"] = "no-store"
        return news_v5.arbitrate(payload)

    @app.post(news_v4.PATH)
    def news_context(payload: news_v4.Context, response: Response, user=USER):
        require(user, "analyst")
        store._validate_source(user, "research", payload.news.source)
        response.headers["Cache-Control"] = "no-store"
        return news_v4.rank(payload)

    @app.post(news_gap.MECHANISM_PATH)
    def news_mechanism(payload: news_gap.News, response: Response, user=USER):
        require(user, "analyst")
        store._validate_source(user, "research", payload.source)
        return news_gap.mechanism_endpoint(payload, response)

    @app.post(news_gap.DIAGNOSTIC_PATH)
    def news_diagnostic(payload: news_gap.News, response: Response, user=USER):
        require(user, "analyst")
        store._validate_source(user, "research", payload.source)
        return news_gap.diagnostic_endpoint(payload, response)

    @app.post(news_gap.PATH)
    def news(payload: news_gap.News, response: Response, user=USER):
        require(user, "analyst")
        store._validate_source(user, "research", payload.source)
        return news_gap.endpoint(payload, response)

    @app.post(analyst_core.reaction.PATH)
    def post_release(
        payload: analyst_core.reaction.ReactionRequest, response: Response, user=USER
    ):
        require(user, "analyst")
        origin = (
            "example"
            if payload.source.startswith("https://example.org/")
            else "research"
        )
        for link in (payload.source, payload.prior.source, payload.market_source):
            store._validate_source(user, origin, link)
        return analyst_core.reaction.endpoint(payload, response)

    @app.post(analyst_followup.PATH)
    def audit_evidence(payload: analyst_followup.Review, response: Response, user=USER):
        origin = check_analyst_request(payload.request, user)
        for doc in payload.documents + payload.archive:
            store._validate_source(user, origin, doc.source)
        return analyst_followup.endpoint(payload, response)

    @app.post("/api/preview")
    def preview(payload: Submission, user=USER):
        return store.preview(user, payload)

    @app.get("/api/records/{ticket}")
    def detail(ticket: str, user=USER):
        return store.detail(user, ticket)

    @app.post("/api/records/{ticket}/decision")
    def decide(ticket: str, payload: Decision, user=USER):
        return store.decide(user, ticket, payload)

    @app.post("/api/records/{ticket}/settlement")
    def settle(ticket: str, payload: Settlement, user=USER):
        return store.settle(user, ticket, payload)

    return app

