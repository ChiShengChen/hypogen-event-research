"""Mocked CLI boundary: safe metadata, honest unknowns, and no provider calls."""
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from research_app import briefs, codex_receipts
from research_app.adapters import AdapterError, Codex, with_call_receipts


ANSWER = {
    "brief": "# Saved public brief\nA fact [E1].",
    "sources": [{"id": "[E1]", "url": "https://issuer.test/filing", "published_on": None, "summary": "A fact."}],
    "unread": [], "searches": 22, "opens": 34,
}


def item(kind, **fields):
    return {"type": "item.completed", "item": {"type": kind, **fields}}


@pytest.fixture(autouse=True)
def version(monkeypatch):
    monkeypatch.setattr(codex_receipts, "cli_version", lambda: "codex-cli 0.172.0-alpha.2")
    monkeypatch.delenv("RESEARCH_CODEX_MODEL", raising=False)


def mock_cli(monkeypatch, *, rows=(), answer=ANSWER, returncode=0, stderr="", suffix=""):
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs))
        assert command[0] == "codex" and "exec" in command
        if answer is not None:
            text = json.dumps(answer) if isinstance(answer, dict) else answer
            Path(command[command.index("--output-last-message") + 1]).write_text(text, encoding="utf-8")
        return SimpleNamespace(returncode=returncode, stdout="\n".join(map(json.dumps, rows)) + suffix, stderr=stderr)

    monkeypatch.setattr("research_app.adapters.subprocess.run", run)
    return calls


def test_receipt_keeps_only_public_final_and_allowlisted_execution_fields(monkeypatch):
    monkeypatch.setenv("RESEARCH_CODEX_MODEL", "requested-model")
    rows = [
        {"type": "thread.started", "model": "observed-model", "thread_id": "PRIVATE_THREAD", "authorization": "PRIVATE_AUTH"},
        item("reasoning", text="PRIVATE_REASONING"),
        item("web_search", action={"type": "search", "query": "issuer filing", "debug": "PRIVATE_SEARCH"},
             results=[{"url": ANSWER["sources"][0]["url"], "private": "PRIVATE_RESULT"}]),
        item("web_search", action={"type": "open_page", "url": ANSWER["sources"][0]["url"]}),
        item("agent_message", text=json.dumps(ANSWER), private="PRIVATE_MESSAGE"),
        {"type": "turn.completed", "usage": {"input_tokens": 120, "cached_input_tokens": 20,
                                            "output_tokens": 40, "private": "PRIVATE_USAGE"}},
    ]
    calls = mock_cli(monkeypatch, rows=rows)
    raw_audit = []
    engine = Codex(audit=raw_audit.extend)
    scoped = with_call_receipts(engine)
    answer, trace = scoped.search(briefs.DirectBrief, briefs.PROMPT, {"公告": "Saved event"})
    receipt, = scoped.call_receipts
    assert answer.model_dump() == ANSWER
    assert receipt["status"] == "success" and receipt["failure"] is None
    assert receipt["requested_model"] == "requested-model" and receipt["observed_model"] == "observed-model"
    assert receipt["cli_version"] == "codex-cli 0.172.0-alpha.2" and receipt["returncode"] == 0
    assert receipt["usage"] == {"input_tokens": 120, "cached_input_tokens": 20, "output_tokens": 40}
    assert receipt["web"]["trace_status"] == "available"
    assert receipt["web"]["observed_searches"] == 1 and receipt["web"]["observed_opens"] == 1
    assert receipt["web"]["urls"] == [ANSWER["sources"][0]["url"]]
    assert receipt["self_reported"] == {"searches": 22, "opens": 34}
    assert receipt["final_output"] == ANSWER and receipt["answer_present"] is True
    assert "PRIVATE_" not in json.dumps([receipt, trace]) and raw_audit == []
    assert not hasattr(engine, "call_receipts") and engine.audit is not None
    assert with_call_receipts(scoped).call_receipts == []
    command, options = calls[0]
    assert len(calls) == 1 and "--json" in command and options["timeout"] == 2700
    assert options["input"].startswith(briefs.PROMPT + "\n")


def test_missing_usage_and_unknown_web_schema_are_unknown_not_zero(monkeypatch):
    rows = [
        item("web_search", action={"type": "future_tool", "url": "https://unobserved.test/"}),
        {"type": "turn.completed"},
    ]
    mock_cli(monkeypatch, rows=rows)
    engine = with_call_receipts(Codex())
    _, trace = engine.search(briefs.DirectBrief, briefs.PROMPT, {})
    receipt, = engine.call_receipts
    assert receipt["requested_model"] is None and receipt["observed_model"] is None
    assert receipt["usage"] == dict.fromkeys(codex_receipts.COUNTS)
    assert receipt["web"]["observed_searches"] is None and receipt["web"]["observed_opens"] is None
    assert receipt["web"]["urls"] == [] and receipt["web"]["trace_status"] == "unavailable"
    assert briefs.doubts(ANSWER["brief"], ANSWER["sources"], [], trace)["source_verification"] == "unavailable"


def test_query_text_and_private_url_fields_cannot_verify_a_source():
    trace = [
        {"type": "web_search", "action": {"type": "search", "query": "https://issuer.test/filing"},
         "debug": {"url": "https://issuer.test/filing"}},
        {"type": "web_search", "action": {"type": "open_page", "url": "https://name:password@issuer.test/"}},
        {"type": "web_search", "action": {"type": "open_page", "url": "https://issuer.test/?access_token=private"}},
    ]
    assert briefs.addresses(trace) == []


def test_legacy_structured_urls_still_support_matching_without_claiming_counts():
    trace = [
        {"action": {"url": "https://issuer.test/filing"}},
        {"results": [{"url": "https://issuer.test/report", "debug": "PRIVATE"}]},
        {"type": "reasoning", "action": {"url": "https://not-a-source.test/"}},
        {"action": {"type": "reasoning", "url": "https://not-a-source.test/"}},
        {"action": {"query": "https://not-a-source.test/"}},
    ]
    assert codex_receipts.trace_urls(trace) == ["https://issuer.test/filing", "https://issuer.test/report"]
    assert briefs.addresses(trace) == [briefs.place(url) for url in codex_receipts.trace_urls(trace)]
    observed = codex_receipts.web([{"type": "item.completed", "item": one} for one in trace]
                                 + [{"type": "turn.completed"}], enabled=True)
    assert observed["observed_searches"] is None and observed["observed_opens"] is None


def test_query_text_and_url_fragments_do_not_leak_credentials_into_receipts():
    rows = [
        item("web_search", action={"type": "search", "query": "https://issuer.test/?access_token=PRIVATE_QUERY",
                                   "queries": ["password PRIVATE_TEXT"]}),
        item("web_search", action={"type": "open_page", "url": "https://issuer.test/callback#access_token=PRIVATE_FRAGMENT"}),
        item("web_search", action={"type": "open_page", "url": "https://issuer.test/?X-Amz-Signature=PRIVATE_SIGNATURE"}),
        {"type": "turn.completed"},
    ]
    receipt = codex_receipts.receipt(requested_model="test-model", version=None, returncode=0,
                                    rows=rows, malformed=0, search=True, present=False)
    assert "PRIVATE" not in json.dumps(receipt)
    assert receipt["web"]["observed_searches"] == 1
    assert receipt["web"]["observed_opens"] == 2
    assert receipt["web"]["urls"] == ["https://issuer.test/callback"]
    assert all("query" not in action and "queries" not in action for action in receipt["web"]["actions"])


def test_legacy_queries_and_incomplete_actions_do_not_invent_open_counts():
    rows = [item("web_search", query="issuer", results=[{"url": "https://issuer.test/"}]),
            {"type": "turn.completed", "usage": {"input_tokens": 0, "output_tokens": 10}}]
    receipt = codex_receipts.receipt(requested_model="", version=None, returncode=0, rows=rows,
                                    malformed=0, search=True, present=False)
    assert receipt["web"]["observed_searches"] == 1 and receipt["web"]["observed_opens"] is None
    assert receipt["web"]["trace_status"] == "partial"
    assert receipt["usage"] == {"input_tokens": 0, "cached_input_tokens": None, "output_tokens": 10}
    unfinished = codex_receipts.web(rows[:-1], enabled=True)
    assert unfinished["observed_searches"] is None and unfinished["observed_opens"] is None


@pytest.mark.parametrize("suffix, present", [("", False), ("PRIVATE_NON_JSON", None)])
def test_read_only_failure_has_safe_classification_even_with_bad_stdout(monkeypatch, suffix, present):
    mock_cli(monkeypatch, answer=None, returncode=1,
             stderr="app-server initialization: Read-only file system (os error 30), PRIVATE_AUTH", suffix=suffix)
    engine = with_call_receipts(Codex())
    with pytest.raises(AdapterError) as caught:
        engine.search(briefs.DirectBrief, briefs.PROMPT, {})
    receipt, = engine.call_receipts
    assert caught.value.execution is receipt
    assert receipt["status"] == "failed" and receipt["failure"]["category"] == "read_only_filesystem"
    assert receipt["returncode"] == 1 and receipt["answer_present"] is present and receipt["final_output"] is None
    assert "PRIVATE" not in str(caught.value) + json.dumps(receipt)
    assert receipt["usage"] == dict.fromkeys(codex_receipts.COUNTS)


def test_invalid_final_is_present_and_cannot_be_treated_as_no_answer(monkeypatch):
    mock_cli(monkeypatch, answer="PRIVATE_INVALID_FINAL")
    engine = with_call_receipts(Codex())
    with pytest.raises(AdapterError) as caught:
        engine.search(briefs.DirectBrief, briefs.PROMPT, {})
    receipt = caught.value.execution
    assert receipt["failure"]["category"] == "invalid_output"
    assert receipt["answer_present"] is True and receipt["final_output"] is None
    assert "PRIVATE" not in json.dumps(receipt)


def test_timeout_keeps_presence_without_saving_partial_messages(monkeypatch):
    def run(command, **kwargs):
        Path(command[command.index("--output-last-message") + 1]).write_text("PRIVATE_PARTIAL_FINAL")
        raise subprocess.TimeoutExpired(command, kwargs["timeout"],
                                        output=json.dumps(item("reasoning", text="PRIVATE_REASONING")).encode())

    monkeypatch.setattr("research_app.adapters.subprocess.run", run)
    engine = with_call_receipts(Codex())
    with pytest.raises(AdapterError) as caught:
        engine.search(briefs.DirectBrief, briefs.PROMPT, {})
    receipt = caught.value.execution
    assert receipt["failure"]["category"] == "timeout" and receipt["returncode"] is None
    assert receipt["answer_present"] is True and receipt["final_output"] is None
    assert "PRIVATE" not in json.dumps(receipt)


def test_direct_write_preserves_receipt_separately_from_product_normalization(monkeypatch):
    mock_cli(monkeypatch, rows=[{"type": "turn.completed", "usage": {"input_tokens": 1, "output_tokens": 2}}])
    monkeypatch.setattr(briefs, "official", lambda *args: ([], []))
    engine = Codex()
    answer = briefs.write({"text": "Saved event", "url": None, "ticker": None}, engine)
    assert answer["sources"][0]["id"] == "E1" and answer["execution"]["final_output"]["sources"][0]["id"] == "[E1]"
    assert answer["doubts"]["source_verification"] == "unavailable"
    assert not hasattr(engine, "call_receipts")


def test_unknown_stream_cannot_establish_absence_of_an_answer(tmp_path):
    assert codex_receipts.answer_present(tmp_path / "missing", [{"type": "future_answer"}]) is None
    assert codex_receipts.answer_present(tmp_path / "missing", [{"type": "item.completed", "item": None}]) is None
    assert codex_receipts.answer_present(tmp_path / "missing", [item("agent_message", text=["New schema"])]) is None
    assert codex_receipts.answer_present(tmp_path / "missing", [item("future_answer", text="Unrecognized")]) is None
    assert codex_receipts.answer_present(tmp_path / "missing", [item("agent_message", text="An answer")]) is True
    assert codex_receipts.answer_present(tmp_path / "missing", []) is False
    unknown = codex_receipts.web([item("web_search", action={"type": "search", "query": "issuer"}),
                                 item("future_web_tool"), {"type": "turn.completed"}], enabled=True)
    assert unknown["observed_searches"] is None and unknown["observed_opens"] is None
    odd = [{"type": ["future"]}, item({"future": "type"})]
    assert codex_receipts.answer_present(tmp_path / "missing", odd) is None
    receipt = codex_receipts.receipt(requested_model="", version=None, returncode=1, rows=odd,
                                    malformed=0, search=True, present=None, problem=codex_receipts.failure("cli_exit"))
    assert receipt["web"]["observed_opens"] is None and receipt["observed_model"] is None
