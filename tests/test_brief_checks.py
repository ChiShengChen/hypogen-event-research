"""What a brief says to look at later: what is noted, when it is looked up, and who decides how it came out."""
import json
from threading import Event as Signal

import pytest
from fastapi.testclient import TestClient

from research_app import brief_checks as checks, briefs
from research_app.adapters import AdapterError
from research_app.api import create_app
from research_app.store import Store
from test_briefs import ANSWER, EVENT, Web

TEXT = """# 甲公司

| 查什麼 | 何時 | 門檻 |
|---|---|---|
| 12 月營收 | 2027/1/10 前 | **≥3.39 億**才符合指引；<2,900 萬則主假說失敗 |
| 新廠 | 2027 年 3 月底 | 仍未動工就轉向劇本 B |
"""


def branch(op, value, effect="supports", quote="≥3.39 億才符合指引"):
    return {"op": op, "value": value, "effect": effect, "then": "照假說", "quote": quote}


FAIL = "<2,900 萬則主假說失敗"


def one(**changes):
    return {"what": "甲公司 2026 年 12 月營收", "unit": "億元", "where": "公開資訊觀測站", "due": "2027-01-10",
            "branches": [branch(">=", 3.39)], **changes}


def found(number=1, **changes):
    return {"number": number, "status": "found", "value": 3.5, "said": "12 月合併營收 350,123 仟元", "url": "https://news.test/r", "published_on": "2027-01-08", "expected_on": None, **changes}


class Model(Web):
    """Writes the saved brief, lists the given checks and finds the given numbers."""
    def __init__(self, noted=(), findings=(), trace=("https://news.test/r",), fails=False):
        super().__init__(ANSWER | {"brief": TEXT})
        self.noted, self.findings, self.met, self.fails, self.calls = list(noted), list(findings), trace, fails, []

    def _generate(self, schema, instruction, data):
        self.calls.append((instruction, data))
        if self.fails:
            raise AdapterError("沒有額度")
        return schema.model_validate({"checks": self.noted})

    def search(self, schema, instruction, data):
        if schema is not checks.Findings:
            return super().search(schema, instruction, data)
        self.calls.append((instruction, data))
        if self.fails:
            raise AdapterError("沒有額度")
        return schema.model_validate({"findings": self.findings}), [{"action": {"url": url}} for url in self.met]


@pytest.fixture
def clock(monkeypatch):
    """``clock("2027-01-10")`` moves to that day."""
    day = ["2026-12-23"]
    monkeypatch.setattr(checks, "today", lambda: day[0])
    return lambda new: day.__setitem__(0, new)


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "checks.db")


def written(store, engine):
    row, _ = briefs.start(store, briefs.BriefInput(**EVENT), engine)
    briefs.run(store, row["id"], engine)
    return row["id"]


def state(store, brief_id):
    return briefs.read(store, brief_id)["checks"]


def test_only_what_the_brief_says_and_the_future_will_answer_is_noted(store, clock):
    wrong = [one(branches=[branch(">=", 3.39, quote="≥3.39 億代表成長")]), one(branches=[branch(">=", 3.5)]), one(due="2026-12-23"), one(due="明年"), one(branches=[]), one(branches=[branch(">=", 0, quote="")])]
    kept = [one(what="甲公司新廠 2027-03-31 前是否動工", unit="是否", due="2027-04-01", branches=[branch("<", 1, "against", "| 仍未動工就轉向劇本 B |")]),
            one(branches=[branch(">=", 3.39, quote="**≥3.39 億**才符合指引"), branch("<", 2900, "against", FAIL), branch("<", 3000, "against", FAIL)])]
    engine = Model([*wrong, *kept])
    got = state(store, written(store, engine))
    (instruction, data), = engine.calls
    assert instruction == checks.NOTE and data == {"今天": "2026-12-23", "假說": TEXT.strip()}
    assert [(c["due"], len(c["branches"])) for c in got["checks"]] == [("2027-01-10", 2), ("2027-04-01", 1)] and got["left_out"] == 6 and got["doing"] is None and got["error"] is None
    row, = briefs.listing(store, 5)
    assert row["checks"]["waiting"] == 2 and row["checks"]["next"] == {"on": "2027-01-10", "what": "甲公司 2026 年 12 月營收"}


def test_the_finder_does_not_see_the_thresholds_and_the_program_decides(store, clock):
    engine = Model([one(branches=[branch(">=", 3.39), branch("<", 2900, "against", FAIL)]), one(what="以後的", due="2027-04-01")], [found()])
    brief_id = written(store, engine)
    checks.look_due(store, engine)
    assert len(engine.calls) == 1  # Nothing is due yet.
    clock("2027-01-10")
    assert checks.look_due(store, engine) == [brief_id]
    instruction, data = engine.calls[-1]
    assert instruction == checks.LOOK and data == {"今天": "2027-01-10", "題目": [{"number": 1, "what": "甲公司 2026 年 12 月營收", "unit": "億元", "where": "公開資訊觀測站"}]}
    first, second = state(store, brief_id)["checks"]
    assert (first["status"], first["value"], first["settled_on"], first["doubts"]) == ("against", 3.5, "2027-01-10", []) and second["status"] == "waiting"
    assert [b["met"] for b in first["branches"]] == [True, True] and "met" not in second["branches"][0]
    checks.look_due(store, engine)
    assert len(engine.calls) == 2  # What is settled is not asked again.


@pytest.mark.parametrize("quote, value, unit, stated", [
    ("減損 >1.8 億：轉向 B", 1.8, "億元", True), ("減損 >1.8 億：轉向 B", 18, "億元", False), ("營業現金流轉正：推翻", 0, "億元", True), ("大幅回升至五成以上", 50, "%", True),
    ("認列低於一半", 50, "%", True), ("超過 2 萬頭", 20000, "頭", True), ("超過 2 萬頭", 20000, "萬頭", False), ("超過 2 萬頭", 2, "萬頭", True), ("單季 <−10", -10, "百萬克朗", True)])
def test_a_threshold_must_stand_in_its_sentence(quote, value, unit, stated):
    row = {"quote": quote, "value": value}
    assert checks._stated(row, unit, checks._plain(f"| 前文 | {quote} | 後文 |")) is stated and not checks._stated(row, unit, "別的假說")


@pytest.mark.parametrize("value, branches, came_out", [
    (3.39, [branch(">=", 3.39)], "supports"), (3.38, [branch(">=", 3.39)], "none"), (5, [branch("<=", 5, "against")], "against"), (5, [branch("<", 5, "against")], "none"),
    (7, [branch(">", 5), branch(">", 6, "against")], "against"), (0, [branch("<", 1, "against")], "against"),
    (26, [branch(">=", 20), branch("<", 15, "against"), branch(">=", 25, "other")], "other"), (22, [branch(">=", 20), branch(">=", 25, "other")], "supports"),
    (3, [branch("<", 5, "against"), branch("<", 6, "other")], "against"), (5.5, [branch("<", 5, "against"), branch("<", 6, "other")], "other"),
    (7, [branch(">", 5, "other"), branch("<", 9)], "supports"), (16, [branch(">", 15, "other"), branch(">", 15, "against")], "against")])
def test_how_a_number_comes_out(value, branches, came_out):
    assert checks.outcome({"value": value, "branches": branches}) == came_out


@pytest.mark.parametrize("value, unit, said, agrees", [
    (31.2, "億元", "12 月營收 3,120,456 仟元", True), (312, "億元", "12 月營收 3,120,456 仟元", False), (31.20456, "新台幣億元", "約 31.2 億元", True), (12.5, "%", "毛利率 12.5%", True),
    (18.5, "百萬瑞典克朗", "18,529 千克朗", True), (0.35, "美元", "每股 0.35 美元", True), (1200, "頭", "1,200 頭", None), (1, "是否", "已公告", None)])
def test_a_number_that_the_source_does_not_state_is_doubted(value, unit, said, agrees):
    assert checks._agrees(value, unit, said) is agrees


def test_a_doubtful_number_is_kept_apart(store, clock):
    engine = Model([one()], [found(value=35, url="https://made.up.test/x")])
    brief_id = written(store, engine)
    clock("2027-01-12")
    checks.look_due(store, engine)
    check, = state(store, brief_id)["checks"]
    assert check["status"] == "supports" and check["doubts"] == ["來源網址沒有出現在這次的搜尋紀錄", "數字和來源的寫法對不上"]
    assert briefs.listing(store, 1)[0]["checks"]["unsure"] == 1 and briefs.listing(store, 1)[0]["checks"]["supports"] == 0


def test_what_is_not_out_yet_is_asked_again_later_and_not_for_ever(store, clock):
    engine = Model([one()], [found(status="not_yet", value=None, expected_on="2027-01-20", said="公司說 1 月 20 日公布")])
    brief_id = written(store, engine)
    clock("2027-01-10")
    checks.look_due(store, engine)
    check, = state(store, brief_id)["checks"]
    assert (check["status"], check["next_try"], check["tries"], check["said"]) == ("waiting", "2027-01-20", 1, "公司說 1 月 20 日公布")
    engine.findings = [found(status="not_found", value=None, expected_on=None)]
    for tries, day in enumerate(("2027-01-20", "2027-01-27", "2027-02-03", "2027-02-10", "2027-02-17"), 2):
        assert state(store, brief_id)["checks"][0]["next_try"] == day
        clock(day)
        checks.look_due(store, engine)
        assert state(store, brief_id)["checks"][0]["tries"] == tries
    assert state(store, brief_id)["checks"][0]["status"] == "lost" and checks.look_due(store, engine) == []


def test_what_did_not_happen_is_looked_up_once_more_before_it_counts(store, clock):
    plant = one(what="甲公司新廠 2027-03-31 前是否動工", unit="是否", due="2027-04-01", branches=[branch("<", 1, "against", "仍未動工就轉向劇本 B")])
    engine = Model([plant], [found(value=0, said="沒有找到動工的消息", url=None)])
    brief_id = written(store, engine)
    clock("2027-04-01")
    checks.look_due(store, engine)
    check, = state(store, brief_id)["checks"]
    assert (check["status"], check["not_seen_on"], check["next_try"], check["said"]) == ("waiting", "2027-04-01", "2027-07-10", "沒有找到動工的消息") and "value" not in check
    clock("2027-07-10")
    checks.look_due(store, engine)
    check, = state(store, brief_id)["checks"]
    assert (check["status"], check["value"], check["settled_on"]) == ("against", 0, "2027-07-10")


def test_a_failure_is_shown_and_waits_until_tomorrow(store, clock):
    engine = Model([one()], [], fails=True)
    brief_id = written(store, engine)
    assert briefs.read(store, brief_id)["status"] == "done" and state(store, brief_id) == {"checks": [], "left_out": 0, "doing": None, "error": "沒有額度"}
    engine.fails = False
    client = TestClient(create_app(store, engine))
    assert client.post(f"/briefs/{brief_id}/checks").status_code == 202 and len(state(store, brief_id)["checks"]) == 1
    engine.fails = True
    clock("2027-01-10")
    assert client.post(f"/briefs/{brief_id}/checks").status_code == 202
    got = state(store, brief_id)
    assert got["error"] == "沒有額度" and (got["checks"][0]["next_try"], got["checks"][0]["tries"]) == ("2027-01-11", 0) and checks.look_due(store, engine) == []
    assert client.post("/briefs/none/checks").status_code == 404
    # An answer that leaves a question out is no try either.
    engine.fails = False
    clock("2027-01-11")
    checks.look_due(store, engine)
    assert (state(store, brief_id)["checks"][0]["next_try"], state(store, brief_id)["checks"][0]["tries"]) == ("2027-01-12", 0)


def test_two_calls_do_not_work_on_one_brief_and_a_cut_off_one_does_not_block_it(store, clock, monkeypatch):
    engine = Model([one()], [found()])
    brief_id = written(store, engine)
    clock("2027-01-10")
    assert checks._claim(store, brief_id, "looking") and checks._claim(store, brief_id, "looking") is None
    assert state(store, brief_id)["doing"] == "looking" and checks.look_due(store, engine) == []
    now = checks.time()
    monkeypatch.setattr(checks, "time", lambda: now + checks.LEASE["looking"] + 1)
    assert state(store, brief_id)["doing"] is None and "服務就停了" in state(store, brief_id)["error"]
    assert checks.look_due(store, engine) == [brief_id] and state(store, brief_id)["checks"][0]["status"] == "supports"


def test_the_service_looks_by_itself_while_it_runs(store, clock, monkeypatch):
    engine, stop = Model([one()], [found()]), Signal()
    brief_id = written(store, engine)
    clock("2027-01-10")
    monkeypatch.setattr(stop, "wait", lambda seconds: stop.set() if seconds == checks.HOUR else None)
    checks.watch(lambda: store, lambda: engine, stop)
    assert state(store, brief_id)["checks"][0]["status"] == "supports"

    def broken():
        raise AdapterError("RESEARCH_MODE")
    stop.clear()
    checks.watch(lambda: store, broken, stop)  # A wrong setting is logged and does not end the service.

    started = []
    monkeypatch.setattr(checks, "watch", lambda *given: started.append(given))
    for mode, wish, runs in (("codex", None, 1), ("codex", "off", 0), ("fixture", None, 0)):
        monkeypatch.setenv("RESEARCH_MODE", mode)
        monkeypatch.delenv("RESEARCH_AUTO_CHECKS", raising=False)
        if wish:
            monkeypatch.setenv("RESEARCH_AUTO_CHECKS", wish)
        started.clear()
        with TestClient(create_app(store, engine)) as client:
            assert client.get("/briefs").status_code == 200
        assert len(started) == runs, (mode, wish)


def test_a_brief_from_a_model_without_plain_calls_has_no_checks(store, clock):
    brief_id = written(store, Web())
    assert briefs.read(store, brief_id)["checks"] is None and briefs.listing(store, 1)[0]["checks"] is None
    assert json.dumps(briefs.read(store, brief_id))
