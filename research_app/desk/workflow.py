"""Tenant- and role-scoped research records. The server owns state transitions."""

import hashlib
import hmac
import json
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import uuid4
from zoneinfo import ZoneInfo

from pydantic import Field, StringConstraints, model_validator

from .. import analyst_numbers as v1
from .. import analyst_v3 as model
from ..schema import Schema
from . import horizon, inquiry, intake, shadow, turns

TZ = ZoneInfo("Asia/Taipei")


def today():
    return datetime.now(TZ).date()


def pack(data):
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def digest(data):
    return hashlib.sha256(pack(data).encode()).hexdigest()


@dataclass(frozen=True)
class Actor:
    tenant: str
    name: str
    role: str


class Failure(Exception):
    def __init__(self, code, message):
        self.code = code
        self.message = message
        super().__init__(message)


def require(actor, role):
    if actor.role != role:
        raise Failure(403, "權限不足。")


class Submission(Schema):
    pricing: horizon.Pricing | None = Field(
        default=None, exclude_if=lambda x: x is None
    )
    intake_csv: Annotated[str, StringConstraints(strip_whitespace=False)] | None = (
        Field(
            default=None, min_length=1, max_length=65536, exclude_if=lambda x: x is None
        )
    )
    request_id: str = Field(pattern=r"^[A-Za-z0-9_-]{12,80}$")
    origin: Literal["example", "research"]
    data: model.Input
    catalog: list[model.Evidence] = Field(default_factory=list, max_length=5)
    budget: int = Field(default=2, ge=0, le=5, strict=True)
    parent: str | None = Field(default=None, pattern="^[a-f0-9]{32}$")

    @model_validator(mode="after")
    def visible(self):
        p = self.data.packet
        if self.pricing and (self.pricing.code, self.pricing.as_of) != (
            p.code,
            p.as_of,
        ):
            raise ValueError("估值公司與基準日須和研究資料一致。")
        if self.intake_csv is not None:
            origin, parsed, _, _ = intake.convert(self.intake_csv)
            if (self.origin, self.data.packet, self.data.sector) != (
                origin,
                parsed.packet,
                parsed.sector,
            ):
                raise ValueError(
                    "試算或送審資料與 CSV 不一致，請修改原始表格後重新匯入。"
                )
        # A catalog is local to this packet, with the same dated evidence rules.
        model.Input(
            packet=self.data.packet,
            sector=self.data.sector,
            evidence=self.data.evidence + self.catalog,
        )
        if self.data.packet.as_of > today():
            raise ValueError("研究截止日晚於今天。")
        return self


class Decision(Schema):
    seal: str = Field(pattern=r"^[a-f0-9]{64}$")
    action: Literal["approve", "return"]
    note: str = Field(min_length=6, max_length=1000)
    checked: bool = Field(strict=True)
    acknowledged: list[str] = Field(default_factory=list, max_length=12)


class Settlement(Schema):
    seal: str = Field(pattern=r"^[a-f0-9]{64}$")
    code: str = Field(pattern="^[0-9]{4}$")
    basis: v1.Basis
    unit: Literal["TWD_m"]
    actual: v1.Statement
    locator: v1.Locator


def sources(sub):
    p = sub.data.packet
    event = p.sales.brief.event
    result = [
        {
            "item": "event",
            "url": event.source,
            "as_of": event.published.isoformat(),
            "locator": event.locator,
        }
    ]
    if p.guide:
        result.append(
            {
                "item": "guidance",
                "url": event.source,
                "as_of": event.published.isoformat(),
                "locator": p.guide.locator,
            }
        )
    for y, url in sorted(p.history_sources.items()):
        result.append(
            {
                "item": "history/" + y,
                "url": url,
                "as_of": None,
                "locator": y + " 月營收表",
            }
        )
    for q in p.quarters:
        result.append(
            {
                "item": q.period,
                "url": q.source,
                "as_of": q.published.isoformat(),
                "locator": p.locator,
            }
        )
    for o in p.sales.observations:
        result.append(
            {
                "item": o.month,
                "url": o.source,
                "as_of": o.available.isoformat(),
                "locator": "月營收",
            }
        )
    for e in sub.data.evidence + sub.catalog:
        result.append(
            {
                "item": e.field,
                "url": e.source,
                "as_of": e.published.isoformat(),
                "obtained": e.obtained.isoformat(),
                "locator": e.locator,
            }
        )
    if sub.intake_csv:
        # Keep the actual dates and locators for every original observation.
        _, _, trail, _ = intake.convert(sub.intake_csv)
        result = trail + [x for x in result if x["item"] in model.FIELDS]
    if sub.pricing:
        result.append(
            {
                "item": "pricing",
                "url": sub.pricing.source,
                "as_of": sub.pricing.as_of.isoformat(),
                "locator": sub.pricing.locator,
            }
        )
    return result


def check_url(url, hosts):
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or u.hostname not in hosts
        or u.port not in (443, None)
        or u.username is not None
    ):
        raise Failure(422, "來源不在此工作區允許的 HTTPS 網域。")


def generate(sub, history):
    """Retrieve only requested fields from the supplied dated catalog, then rerun."""
    pending = {e.field: e for e in sub.catalog}
    current = sub.data
    report = model.forecast(current, history)
    steps = []
    for _ in range(sub.budget):
        if report["decision"] == "blocked":
            break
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
    if sub.intake_csv:
        report["intake"] = intake.convert(sub.intake_csv)[3]
    report["v6_shadow"] = shadow.compare(current, report)
    report["turn_v7"] = turns.review(current, report)
    report["inquiry_v8"] = inquiry.review(current, report)
    report["horizon_v9"] = horizon.review(current, report, sub.pricing)
    report["rechecks"] = steps
    report["unused"] = sorted(pending)
    return report


def _stamp():
    return datetime.now(UTC).isoformat(timespec="microseconds")


class Ledger:
    """Append-only within the application. OS access and backup safety remain operator duties."""

    def __init__(self, path, key, domains):
        self.path = Path(path)
        self.key = key
        if len(key) < 32:
            raise ValueError("audit key too short")
        self.domains = domains
        self.path.parent.mkdir(exist_ok=True, parents=True)
        with self.transaction() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS journal (
                tenant TEXT NOT NULL, ticket TEXT NOT NULL, seq INTEGER NOT NULL,
                kind TEXT NOT NULL, owner TEXT NOT NULL, actor TEXT NOT NULL,
                stamp TEXT NOT NULL, request_id TEXT, previous TEXT NOT NULL,
                payload TEXT NOT NULL, seal TEXT NOT NULL,
                PRIMARY KEY(tenant,ticket,seq), UNIQUE(tenant,owner,request_id)
            );
            CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON journal
              BEGIN SELECT RAISE(ABORT,'immutable journal'); END;
            CREATE TRIGGER IF NOT EXISTS no_delete BEFORE DELETE ON journal
              BEGIN SELECT RAISE(ABORT,'immutable journal'); END;
            CREATE INDEX IF NOT EXISTS recent_rows ON journal (tenant,stamp);
            """)

    @contextmanager
    def transaction(self, write=False):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _seal(self, record):
        return hmac.digest(self.key, pack(record).encode(), "sha256").hex()

    def _append(self, db, actor, kind, payload, *, prior=None, request_id=None):
        r = {
            "tenant": actor.tenant,
            "ticket": prior["ticket"] if prior else uuid4().hex,
            "seq": prior["seq"] + 1 if prior else 1,
            "kind": kind,
            "owner": prior["owner"] if prior else actor.name,
            "actor": actor.name,
            "stamp": _stamp(),
            "request_id": request_id,
            "previous": prior["seal"] if prior else "",
            "payload": pack(payload),
        }
        db.execute(
            "INSERT INTO journal VALUES (:tenant,:ticket,:seq,:kind,:owner,:actor,:stamp,:request_id,:previous,:payload,:seal)",
            {**r, "seal": self._seal(r)},
        )
        return r["ticket"]

    def _records(self, db, user, ticket):
        rows = []
        for item in db.execute(
            "SELECT * FROM journal WHERE tenant=? AND ticket=? ORDER BY seq",
            (user.tenant, ticket),
        ):
            data = dict(item)
            seal = data.pop("seal")
            if (
                data["seq"] != len(rows) + 1
                or data["previous"] != (rows[-1]["seal"] if rows else "")
                or not hmac.compare_digest(seal, self._seal(data))
            ):
                raise Failure(409, "紀錄校驗失敗，已停止讀取。")
            rows.append({**data, "seal": seal, "payload": json.loads(data["payload"])})
        if (
            not rows
            or (user.role == "analyst" and rows[0]["owner"] != user.name)
            or (
                user.role == "reader"
                and rows[-1]["kind"] not in ("approved", "settled")
            )
        ):
            raise Failure(404, "找不到此案。")
        return rows

    @staticmethod
    def _view(user, rows, short=False):
        root = rows[0]["payload"]
        report = root["report"]
        result = {
            "id": rows[0]["ticket"],
            "state": rows[-1]["kind"],
            "seal": rows[-1]["seal"],
            "created": rows[0]["stamp"],
            "origin": root["submission"]["origin"],
            **{
                k: report[k]
                for k in ("period", "issuer", "code", "decision", "as_of", "model")
            },
        }
        if not short:
            result.update(
                report=report,
                input_digest=root["input_digest"],
                sources=root["sources"],
                audit=[
                    {
                        k: r[k]
                        for k in ("seq", "kind", "stamp", "actor", "previous", "seal")
                    }
                    for r in rows
                ],
            )
            if user.role != "reader":
                result["submission"] = root["submission"]
                result["actions"] = [r["payload"] for r in rows[1:]]
            if rows[-1]["kind"] == "settled":
                result["actual"] = rows[-1]["payload"]["actual"]
                result["actual_locator"] = rows[-1]["payload"]["locator"]
        return result

    def detail(self, user, ticket):
        with self.transaction() as db:
            return self._view(user, self._records(db, user, ticket))

    def listing(self, user, limit=50, offset=0):
        where = "tenant=? AND seq=1"
        values = [user.tenant]
        if user.role == "analyst":
            where += " AND owner=?"
            values.append(user.name)
        if user.role == "reader":
            where += " AND ticket IN (SELECT ticket FROM journal WHERE tenant=? AND kind='approved')"
            values.append(user.tenant)
        with self.transaction() as db:
            ids = db.execute(
                "SELECT ticket FROM journal WHERE "
                + where
                + " ORDER BY stamp DESC LIMIT ? OFFSET ?",
                (*values, limit, offset),
            ).fetchall()
            return [
                self._view(user, self._records(db, user, item[0]), True) for item in ids
            ]

    def _history(self, db, user, sub):
        if sub.origin == "example":
            return []
        # Only genuine forward registrations with subsequent settlement can calibrate.
        # Never insert a retrospective submission as if it had existed on the as-of date.
        earlier = {}
        reviewer = Actor(user.tenant, user.name, "reviewer")
        for item in db.execute(
            "SELECT ticket FROM journal WHERE tenant=? AND kind='settled' ORDER BY stamp",
            (user.tenant,),
        ):
            root, approval, end = self._records(db, reviewer, item[0])
            r = root["payload"]["report"]
            if (
                root["payload"]["submission"]["origin"] != "research"
                or r["model"] != model.VERSION
                or datetime.fromisoformat(root["stamp"])
                .astimezone(TZ)
                .date()
                .isoformat()
                != r["as_of"]
                or datetime.fromisoformat(approval["stamp"])
                .astimezone(TZ)
                .date()
                .isoformat()
                >= end["payload"]["actual"]["published"]
            ):
                continue
            key = (r["code"], r["period"], r["budget"])
            rec = {**end["payload"]["feedback"]}
            rec["available"] = date.fromisoformat(rec["available"])
            earlier.setdefault(key, model.Feedback(**rec))
        return list(earlier.values())

    def _validate_source(self, user, origin, link):
        hosts = {"example.org"} if origin == "example" else self.domains[user.tenant]
        check_url(link, hosts)

    def _inputs(self, user, sub):
        require(user, "analyst")
        citations = sources(sub)
        for c in citations:
            self._validate_source(user, sub.origin, c["url"])
        return citations

    def preview(self, user, sub):
        self._inputs(user, sub)
        with self.transaction() as db:
            report = generate(sub, self._history(db, user, sub))
        return {
            "report": report,
            "preview_digest": digest([sub.model_dump(mode="json"), report]),
        }

    def create(self, user, sub, preview_digest=None):
        citations = self._inputs(user, sub)
        raw = sub.model_dump(mode="json")
        fingerprint = digest(raw)
        with self.transaction(True) as db:
            found = db.execute(
                "SELECT ticket FROM journal WHERE tenant=? AND owner=? AND request_id=?",
                (user.tenant, user.name, sub.request_id),
            ).fetchone()
            if found:
                old = self._records(db, user, found[0])
                if old[0]["payload"]["input_digest"] != fingerprint:
                    raise Failure(409, "請求識別碼已用於不同的資料。")
                return self._view(user, old)
            if sub.parent:
                earlier = self._records(db, user, sub.parent)
                parent = earlier[0]["payload"]
                prev = parent["report"]
                if (
                    earlier[-1]["kind"] != "returned"
                    or parent["submission"]["origin"] != sub.origin
                    or (prev["code"], prev["period"])
                    != (sub.data.packet.code, sub.data.packet.sales.brief.target)
                ):
                    raise Failure(409, "修訂必須連回同公司、同一季的退回案件。")
            report = generate(sub, self._history(db, user, sub))
            if preview_digest and digest([raw, report]) != preview_digest:
                raise Failure(409, "試算內容或校準資料已改變，請重新試算。")
            ticket = self._append(
                db,
                user,
                "pending",
                {
                    "submission": raw,
                    "report": report,
                    "input_digest": fingerprint,
                    "sources": citations,
                },
                request_id=sub.request_id,
            )
            return self._view(user, self._records(db, user, ticket))

    def decide(self, user, ticket, decision):
        require(user, "reviewer")
        with self.transaction(True) as db:
            rows = self._records(db, user, ticket)
            last = rows[-1]
            if last["owner"] == user.name:
                raise Failure(403, "不能核准自己的案件。")
            if last["kind"] != "pending" or last["seal"] != decision.seal:
                raise Failure(409, "案件版本已改變，請重新載入。")
            approved = decision.action == "approve"
            report = last["payload"]["report"]
            if approved and (
                report["decision"] == "blocked"
                or not decision.checked
                or set(decision.acknowledged) != set(report["triggers"])
            ):
                raise Failure(409, "須核對來源、逐項確認風險且具備可用股數，才能核准。")
            self._append(
                db,
                user,
                "approved" if approved else "returned",
                decision.model_dump(mode="json"),
                prior=last,
            )
            return self._view(user, self._records(db, user, ticket))

    def settle(self, user, ticket, submission):
        require(user, "reviewer")
        with self.transaction(True) as db:
            rows = self._records(db, user, ticket)
            last = rows[-1]
            root = rows[0]["payload"]
            r = root["report"]
            if last["kind"] != "approved" or last["seal"] != submission.seal:
                raise Failure(409, "只能對已核准且尚未對帳的版本登錄實績。")
            if (r["code"], r["eps_basis"]) != (submission.code, submission.basis):
                raise Failure(422, "公司或 EPS 口徑不符。")
            self._validate_source(
                user, root["submission"]["origin"], submission.actual.source
            )
            f = model.settle(r, submission.actual, today())
            data = {
                **submission.model_dump(mode="json"),
                "feedback": {**asdict(f), "available": f.available.isoformat()},
            }
            self._append(db, user, "settled", data, prior=last)
            return self._view(user, self._records(db, user, ticket))
