"""The long brief that is asked for directly: what the model gets, what is saved, and what the program notices."""
import json
from pathlib import Path
from threading import Event as Signal

import pytest
from fastapi.testclient import TestClient

from research_app import briefs
from research_app.adapters import AdapterError, Codex, LinkedFixture, _timeout
from research_app.api import create_app
from research_app.store import Store
from test_tw_open_data import Site

TEST = Path(__file__).resolve().parents[1] / "research" / "hypogen2" / "head_to_head"
ANSWER = {
    "brief": "# 甲公司擴產：先花錢，後年才賺\n\n## 0. 結論\n營收 5 億元 [E1]，公司說明見 [E2、E9]。",
    "sources": [{"id": "E1", "url": "https://www.news.test/a/?utm_source=x", "published_on": "2026-12-01", "summary": "營收 5 億元。"},
                {"id": "[E2]", "url": "https://made.up.test/b", "published_on": None, "summary": "公司說明。"}],
    "unread": [{"url": "https://news.test/report.pdf", "what": "第三季財報"}], "searches": 3, "opens": 4,
}
EVENT = {"text": "甲公司董事會通過擴產", "url": "https://news.test/a"}


class Web:
    """A model with the web that gives a saved answer, or fails."""
    identity = {"mode": "codex", "model": "saved"}

    def __init__(self, answer=ANSWER, trace=("https://news.test/a",), error=None):
        self.answer, self.trace, self.error, self.asked = answer, trace, error, []

    def search(self, schema, instruction, data):
        self.asked.append((instruction, data))
        if self.error:
            raise self.error
        return schema.model_validate(self.answer), [{"type": "web_search", "action": {"type": "open_page", "url": url}} for url in self.trace]


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "briefs.db")


@pytest.fixture(autouse=True)
def site(monkeypatch):
    """The official tables, from memory. ``asked`` shows which were read."""
    site = Site()
    monkeypatch.setattr(briefs.tw_open_data, "reader", lambda: site)
    monkeypatch.setattr(briefs.product_revenue, "reader", lambda: None)
    return site


def made(store, engine, event=EVENT):
    client = TestClient(create_app(store, engine))
    started = client.post("/briefs", json=event)
    assert started.status_code == 202 and started.json()["status"] == "running"
    return client.get(f"/briefs/{started.json()['id']}").json()


def test_the_prompt_is_the_one_that_was_tested():
    assert briefs.PROMPT == (TEST / "direct.txt").read_text(encoding="utf-8").rstrip("\n")


def test_a_brief_is_written_in_the_background_and_saved(store, site):
    engine = Web()
    got = made(store, engine)
    (instruction, data), = engine.asked
    assert instruction == briefs.PROMPT and data["公告"] == EVENT["text"] and data["公告網址"] == EVENT["url"] and set(data) == {"公告", "公告網址", "今天"}
    assert site.asked == []  # Nothing points to a listed company, so nothing is downloaded.
    assert got["status"] == "done" and got["title"] == "甲公司擴產：先花錢，後年才賺" and got["finished_at"] >= got["created_at"]
    assert got["brief"] == ANSWER["brief"] and [row["id"] for row in got["sources"]] == ["E1", "E2"] and got["opens"] == 4 and got["version"] == briefs.VERSION
    # It is still there after a restart, and the list shows it without its text.
    client = TestClient(create_app(Store(store.path), engine))
    assert client.get(f"/briefs/{got['id']}").json() == got
    row, = client.get("/briefs").json()["briefs"]
    assert (row["id"], row["title"], row["status"]) == (got["id"], got["title"], "done") and "brief" not in row and "request" not in row


def test_what_leads_nowhere_is_listed_and_the_text_is_left_alone(store):
    got = made(store, Web())
    assert got["doubts"] == {"no_source": ["E9"], "not_searched": ["E2"],
                             "source_verification": "available", "source_verification_reason": None}
    page = got["markdown"]
    assert page.startswith(ANSWER["brief"] + "\n\n## 資料來源\n\n- [E1] https://www.news.test/a/?utm_source=x（2026-12-01）\n- [E2] https://made.up.test/b（日期不明）")
    assert "- 引用了，但沒有列出來源：E9\n" in page and "請先打開確認：E2\n" in page and "https://news.test/report.pdf　第三季財報" in page
    # A tool that reports no address at all proves nothing about the sources.
    unverified = made(store, Web(trace=()))
    assert unverified["doubts"]["not_searched"] == []
    assert unverified["doubts"]["source_verification"] == "unavailable"
    assert "空清單不代表已通過" in unverified["markdown"]


def test_a_careless_source_does_not_cost_the_brief(store):
    careless = [{"id": "E1", "url": "http://[broken", "published_on": "2026-12", "summary": ""}, {"id": "E1", "url": "", "published_on": "近期", "summary": "同號"}]
    got = made(store, Web(ANSWER | {"sources": careless}))
    assert got["status"] == "done" and got["doubts"]["not_searched"] == ["E1"] and "http://[broken（2026-12）" in got["markdown"]


def test_official_figures_go_in_with_the_question(store, site):
    answer = ANSWER | {"brief": "11 月營收 [T1]，損益 [T2]，另見 [T3]。"}
    engine = Web(answer)
    got = made(store, engine, {"text": "擴產公告", "ticker": "2330.TW"})
    (instruction, data), = engine.asked
    assert instruction == briefs.PROMPT + briefs.OFFICIAL and [row["id"] for row in data["官方資料"]] == ["T1", "T2"] and "台積電（2330" in data["官方資料"][0]["內容"]
    assert got["doubts"]["no_source"] == ["T3"] and got["notes"] == [briefs.tw_open_data.REASONS["added"]]
    assert "，程式讀取）" in got["markdown"] and got["official"][0]["url"].startswith(briefs.tw_open_data.SITE)


def test_an_american_company_without_access_to_the_sec_still_gets_a_brief(store, site):
    got = made(store, Web(), {"text": "Acme (Nasdaq: ACME) to buy Beta"})
    assert got["status"] == "done" and got["official"] == [] and got["notes"] == [briefs.product_revenue.REASONS["unconfigured"]]


@pytest.mark.parametrize("error, words", [(AdapterError("Codex CLI 請求逾時"), "Codex CLI 請求逾時"), (RuntimeError("secret"), "沒有預期到的錯誤")])
def test_a_failure_is_saved_with_its_reason(store, error, words):
    got = made(store, Web(error=error))
    assert got["status"] == "failed" and words in got["error"] and "secret" not in got["error"] and "brief" not in got and got["title"] == EVENT["text"]


def test_a_failed_execution_is_readable_and_does_not_trigger_follow_up(store, monkeypatch):
    receipt = {"schema_version": 1, "status": "failed", "answer_present": False, "final_output": None,
               "failure": {"category": "read_only_filesystem", "message": "Codex CLI 初始化遇到唯讀檔案系統。"}}
    followed = []
    monkeypatch.setattr(briefs, "follow_up", lambda *args: followed.append(args))
    got = made(store, Web(error=AdapterError(receipt["failure"]["message"], execution=receipt)))
    assert got["status"] == "failed" and got["execution"] == receipt
    assert "brief" not in got and "markdown" not in got and not followed
    assert briefs.read(Store(store.path), got["id"]) == got
    assert briefs.markdown({"execution": receipt}) == ""


def test_old_saved_sources_are_unverified_until_trace_coverage_is_explicit():
    answer = ANSWER | {"official": [], "doubts": {"no_source": [], "not_searched": []}}
    assert briefs.SOURCE_UNVERIFIED in briefs.markdown(answer)
    assert briefs.SOURCE_UNVERIFIED not in briefs.markdown(answer | {"sources": []})
    assert briefs.SOURCE_UNVERIFIED not in briefs.markdown(answer | {
        "doubts": answer["doubts"] | {"source_verification": "available"},
    })


def test_the_same_request_is_not_written_twice_at_once(store):
    payload = briefs.BriefInput(**EVENT)
    first, new = briefs.start(store, payload, Web())
    again, also_new = briefs.start(store, payload, Web())
    assert new and not also_new and again["id"] == first["id"]
    briefs.run(store, first["id"], Web())
    assert briefs.start(store, payload, Web())[1]


def test_a_brief_whose_server_stopped_does_not_look_busy(store, monkeypatch):
    row, _ = briefs.start(store, briefs.BriefInput(**EVENT), Web())
    now = briefs.time()
    monkeypatch.setattr(briefs, "time", lambda: now + briefs.LEASE + 1)
    assert briefs.read(store, row["id"])["status"] == "interrupted" and "沒有寫完" in briefs.listing(store, 5)[0]["error"]

    class Once(Signal):
        """Waits for one beat only."""
        def wait(self, timeout=None):
            done = self.is_set()
            self.set()
            return done

    briefs._beat(store, row["id"], Once())
    assert briefs.read(store, row["id"])["status"] == "running"


def test_what_is_refused(store):
    client = TestClient(create_app(store, Web()), raise_server_exceptions=False)
    for body in ({}, {"text": " "}, {"ticker": "2330"}, {"text": "x", "ticker": "013870"}, {"url": "ftp://news.test/a"}, {"text": "x", "as_of": "2026-01-01T00:00:00Z"}):
        assert client.post("/briefs", json=body).status_code == 422, body
    assert client.get("/briefs/none").status_code == 404 and client.get("/briefs").json() == {"briefs": []}
    offline = TestClient(create_app(store, LinkedFixture())).post("/briefs", json=EVENT)
    assert offline.status_code == 502 and "RESEARCH_MODE=codex" in offline.json()["detail"]


def test_one_long_call_gets_the_time_it_needs():
    assert callable(Codex.search) and _timeout(briefs.DirectBrief, 120) == 2700


def test_the_twelve_tested_answers_pass_through_the_product(store):
    for name in json.loads((TEST / "direct_files.json").read_text()).values():
        answer = json.loads((TEST / "responses" / f"{name}.json").read_text(encoding="utf-8"))
        got = made(store, Web(answer, [row["url"] for row in answer["sources"]]))
        assert got["status"] == "done" and got["doubts"] == {
            "no_source": [], "not_searched": [], "source_verification": "available", "source_verification_reason": None,
        } and got["title"].strip("# ")
    assert len(briefs.listing(store, 500)) == 12


def test_the_page_is_served_and_never_writes_html(store):
    client = TestClient(create_app(store, Web()))
    assert "長篇假說" in client.get("/workbench/briefs").text and '"/workbench/briefs"' in client.get("/").text
    script = client.get("/workbench-assets/briefs.js").text
    assert client.get("/workbench-assets/briefs.css").status_code == 200
    assert not any(word in script for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"))
