"""Long briefs, asked for directly: one model call with the web, saved together with its event.

The prompt won all twelve events of a blind test against the pipeline in ``deep_brief``
(research/hypogen2/head_to_head). The program adds only what needs no model: official figures go in
with the question, and citations that lead nowhere are listed. It never changes the text.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import re
from threading import Event as Signal, Thread
from time import time
from typing import Annotated, ClassVar
from urllib.parse import parse_qsl, unquote, urlsplit
from uuid import uuid4

from pydantic import Field, model_validator

from . import brief_checks, codex_receipts, product_revenue, tw_open_data
from .adapters import AdapterError, with_call_receipts
from .auto_intake import MAX_TEXT, Ticker
from .schema import Event, Nonempty, Schema
from .store import MissingReport, encode

logger = logging.getLogger(__name__)
VERSION = "direct-1"  # Saved with every brief. Change it when the prompt changes.
BEAT, LEASE = 30, 100  # Seconds. A brief whose server stops shows as interrupted once its lease runs out.

# The text that was tested, in research/hypogen2/head_to_head/direct.txt.
PROMPT = """你是公司基本面與產業鏈研究員。最後面有一則公司公告。請上網查資料，寫一份給專業投資人看的深度假說，使用繁體中文。

我要知道的是：
- 這件事怎麼一步一步傳到公司的營收、毛利、營業利益與現金流。每一步要什麼條件、隔多久、會斷在哪裡。
- 影響有多大。公司沒有揭露的數字可以自己設假設，但要把量級算出來，寫出算式與高低範圍，並和公司實際的營收與獲利比較。
- 供應鏈往上游、往下游各有誰，瓶頸在哪裡，誰拿走利潤，誰受害。
- 主假說，加上至少兩個機制不同的劇本。每個劇本寫出財務上的結果、看到什麼會支持它、看到什麼會推翻它。
- 別的解釋，以及已經公開、可能推翻主假說的事實。
- 接下來查什麼、去哪裡查、何時會有、數字到多少就改變看法。
- 還缺什麼資料，補上後哪個結論可能翻轉。

寫作規則：
- 查到的事實後面加來源編號，例如 [E3]。自己算的寫出算式。假設、背景知識和你的判斷都要寫明是假設、背景或推論，不可寫成已揭露。
- 沒有讀到內容的文件不可以引用，也不可推測內容，更不可因此說公司沒有揭露。
- 不要編造引文、市場共識、股價、目標價或機率。
- 篇幅沒有上限，讀者會讀完，一萬字左右很正常。長度由內容決定，不要重複。
- 怎麼進行由你安排。交出前，把每個數字和算式與來源對過一次。

搜尋最多 22 次，開網頁最多 34 次，不必用完。

輸出一個 JSON 物件，剛好五個欄位：
- "brief"：整份內容，markdown 格式。
- "sources"：引用過的來源，每筆 {"id":"E1","url":"...","published_on":"YYYY-MM-DD" 或 null,"summary":"..."}。summary 用自己的話寫從那一頁讀到什麼。正文引用它的每個數字和事實，連同單位與期間，都要寫在這裡。
- "unread"：知道存在、值得看、但沒有讀到內容的文件，每筆 {"url":"...","what":"..."}，沒有就空陣列。
- "searches" 和 "opens"：實際搜尋與開網頁的次數，整數。"""

# Added only when the program has read such figures.
OFFICIAL = """

輸入的「官方資料」是程式剛從公開資訊觀測站或 SEC 讀到的數字，編號是 T1、T2 等。可以直接引用，例如 [T1]，不必再查，也不要列進 sources。"""

CITATION = re.compile(r"\[([ET]\d{1,3}(?:\s*[,，、]\s*[ET]\d{1,3})*)\]")
SOURCE_UNVERIFIED = "搜尋紀錄沒有可核對的網址，無法確認來源是否出現在本次搜尋；空清單不代表已通過。"


class BriefInput(Schema):
    text: str | None = Field(default=None, min_length=1, max_length=MAX_TEXT)
    url: Annotated[str, Field(pattern=r"^https?://[^\s/]+\S*$", max_length=2048)] | None = None
    ticker: Ticker | None = None

    @model_validator(mode="after")
    def names_an_event(self):
        if not (self.text or self.url):
            raise ValueError("請貼上公告標題或內文，或填公告網址。")
        return self


# Loose on purpose: a source with a half date must not cost the whole brief.
class Source(Schema):
    id: str
    url: str
    published_on: str | None
    summary: str


class Unread(Schema):
    url: str
    what: str


class DirectBrief(Schema):
    generation_timeout: ClassVar[int] = 2700
    brief: Nonempty
    sources: list[Source]
    unread: list[Unread]
    searches: int
    opens: int


def official(request, now):
    """``(rows, notes)``: what the program can read about the company without a model. No failure stops a brief."""
    text, ticker = request["text"] or "", request["ticker"]
    event, taiwan = tw_open_data.enrich(Event(event_text=text or request["url"], as_of=now), ticker, [], tw_open_data.reader(), live=True)
    abroad = None if tw_open_data.is_code(ticker) else ticker or product_revenue.find_ticker(text)
    event, filings = product_revenue.enrich(event, abroad, product_revenue.reader(), live=True) if abroad else (event, None)
    rows = [{"id": f"T{n}", "url": doc.source, "published_on": doc.published_at.date().isoformat(), "summary": "\n".join(doc.paragraphs.values())}
            for n, doc in enumerate(event.documents, 1)]
    return rows, [audit["reason"] + audit.get("problem", "") for audit in (taiwan, filings) if audit]


def place(url):
    """An address without what a tool may add to it or drop from it."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    query = sorted(pair for pair in parse_qsl(parts.query) if not pair[0].startswith("utm_"))
    return parts.netloc.lower().removeprefix("www."), unquote(parts.path).rstrip("/"), query


def addresses(trace):
    """Explicit web URL fields; a URL merely mentioned in a query proves nothing."""
    return [place(url) for url in codex_receipts.trace_urls(trace)]


def doubts(text, sources, given, trace):
    """Citations without a source, and sources whose address the search tool never reported."""
    cited = [one for group in CITATION.findall(text) for one in re.findall(r"[ET]\d+", group)]
    known = {row["id"] for row in sources + given}
    met = addresses(trace)
    unmet = [row["id"] for row in sources if met and place(row["url"]) not in met]
    return {"no_source": [one for one in dict.fromkeys(cited) if one not in known], "not_searched": list(dict.fromkeys(unmet)),
            "source_verification": "available" if met else "unavailable",
            "source_verification_reason": None if met else SOURCE_UNVERIFIED}


def write(request, adapter):
    """Ask for one brief and return what is saved."""
    now = datetime.now(timezone.utc)
    rows, notes = official(request, now)
    names = {"text": "公告", "url": "公告網址", "ticker": "股票代號"}
    data = {name: request[key] for key, name in names.items() if request[key]} | {"今天": now.astimezone(tw_open_data.TAIPEI).date().isoformat()}
    if rows:
        data["官方資料"] = [{"id": row["id"], "來源": row["url"], "內容": row["summary"]} for row in rows]
    scoped = with_call_receipts(adapter)
    found, trace = scoped.search(DirectBrief, PROMPT + OFFICIAL * bool(rows), data)
    answer = found.model_dump(mode="json")
    answer["sources"] = [{**row, "id": row["id"].strip("[] ")} for row in answer["sources"]]
    receipts = getattr(scoped, "call_receipts", [])
    return {**answer, "official": rows, "notes": notes, "doubts": doubts(answer["brief"], answer["sources"], rows, trace),
            "version": VERSION, "adapter": getattr(adapter, "identity", {}),
            **({"execution": receipts[-1]} if receipts else {})}


def _title(text):
    line = next((line for line in text.splitlines() if line.strip()), "")
    return line.lstrip("# ").replace("**", "").strip()[:160]


def _shown(row):
    """One saved row. A lease that ran out means that the server stopped while it was writing."""
    out = dict(zip(("id", "created_at", "finished_at", "status", "title", "error", "request"), row))
    if out["status"] == "running" and row[7] <= time():
        out |= {"status": "interrupted", "error": "寫到一半服務就停了，這份沒有寫完。"}
    return {**out, "request": json.loads(out["request"])}


COLUMNS = "id, created_at, finished_at, status, title, error, request, lease_until"


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def start(store, payload, adapter):
    """Save the request and return ``(row, new)``. The same request is not written twice at the same time."""
    if not callable(getattr(adapter, "search", None)):
        raise AdapterError("長篇假說要上網查資料，請用 RESEARCH_MODE=codex 啟動服務。")
    request, brief_id = encode(payload.model_dump()), uuid4().hex[:12]
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        same = db.execute(f"SELECT {COLUMNS} FROM briefs WHERE request = ? AND status = 'running' AND lease_until > ?", (request, time())).fetchone()
        if same:
            return _shown(same), False
        db.execute("INSERT INTO briefs (id, created_at, status, title, request, lease_until) VALUES (?, ?, 'running', ?, ?, ?)",
                   (brief_id, _now(), _title(payload.text or payload.url), request, time() + LEASE))
    return read(store, brief_id), True


def _beat(store, brief_id, stop):
    while not stop.wait(BEAT):
        with store.connection() as db:
            db.execute("UPDATE briefs SET lease_until = ? WHERE id = ?", (time() + LEASE, brief_id))


def run(store, brief_id, adapter):
    """Write the brief and save it. Nobody waits for this call, so every outcome goes into the row."""
    stop, answer, error, title = Signal(), None, None, None
    Thread(target=_beat, args=(store, brief_id, stop), daemon=True).start()
    try:
        answer = write(read(store, brief_id)["request"], adapter)
        title = _title(answer["brief"])
    except AdapterError as exc:
        error = str(exc)
        if exc.execution is not None:
            answer = {"execution": exc.execution}
    except Exception:
        logger.exception("brief %s failed", brief_id)
        error = "程式發生沒有預期到的錯誤，細節在伺服器的紀錄裡。"
    finally:
        stop.set()
    with store.connection() as db:
        db.execute("UPDATE briefs SET status = ?, finished_at = ?, error = ?, title = COALESCE(?, title), answer = ? WHERE id = ?",
                   ("failed" if error else "done", _now(), error, title, encode(answer) if answer else None, brief_id))
    if answer and not error:
        follow_up(store, brief_id, adapter)


def follow_up(store, brief_id, adapter):
    """Note what a finished brief says to look at later, or look up what is due by now."""
    row = read(store, brief_id)
    if row["status"] != "done" or not callable(getattr(adapter, "_generate", None)):
        return
    if row["checks"] and row["checks"]["checks"]:
        brief_checks.look(store, brief_id, adapter)
    else:
        brief_checks.note(store, brief_id, row["brief"], adapter)


def listing(store, limit):
    with store.connection() as db:
        rows = db.execute(f"SELECT {COLUMNS} FROM briefs ORDER BY rowid DESC LIMIT ?", (limit,)).fetchall()
    checks = brief_checks.read(store)
    return [{**{key: value for key, value in _shown(row).items() if key != "request"},
             "checks": brief_checks.tally(checks[row[0]]) if row[0] in checks else None} for row in rows]


def read(store, brief_id):
    """The request, how it went and, once it is there, the brief with everything that belongs to it."""
    with store.connection() as db:
        row = db.execute(f"SELECT {COLUMNS}, answer FROM briefs WHERE id = ?", (brief_id,)).fetchone()
    if row is None:
        raise MissingReport("找不到這份假說")
    out, answer = _shown(row), json.loads(row[8]) if row[8] else {}
    return {**out, **answer, "checks": brief_checks.read(store).get(brief_id), **({"markdown": markdown(answer)} if answer.get("brief") else {})}


def markdown(answer):
    """The brief as one file, with its sources and what the program noticed."""
    if not answer.get("brief"):
        return ""
    page = [answer["brief"], "", "## 資料來源", ""]
    page += [f"- [{row['id']}] {row['url']}（{row['published_on'] or '日期不明'}{'，程式讀取' * (row in answer['official'])}）" for row in answer["official"] + answer["sources"]]
    if answer["unread"]:
        page += ["", "## 沒有讀到內容的文件", "", *(f"- {row['url']}　{row['what']}" for row in answer["unread"])]
    unverified = bool(answer["sources"]) and answer["doubts"].get("source_verification") != "available"
    if unverified or any(answer["doubts"].get(key) for key in DOUBTS):
        page += ["", "## 程式核對", ""]
        page += [f"- {text}：{'、'.join(answer['doubts'][key])}" for key, text in DOUBTS.items() if answer["doubts"].get(key)]
        if unverified:
            reason = answer["doubts"].get("source_verification_reason")
            page += ["- " + (reason if isinstance(reason, str) and reason else SOURCE_UNVERIFIED)]
    return "\n".join(page) + "\n"


DOUBTS = {"no_source": "引用了，但沒有列出來源", "not_searched": "來源網址沒有出現在這次的搜尋紀錄，請先打開確認"}
