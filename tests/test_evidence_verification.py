import json
from pathlib import Path

import pytest

from research_app import evidence_verification as ev
from research_app.adapters import ScenarioCodex, ScenarioLive, with_generation
from research_app.research import build_report
from research_app.schema import Event
from research.adaptive_generation.v17.replay import Replay, read


SOURCES = {"q1:a": "合併營收 1,250，營業利益 250，毛利率 20%。",
           "q1:b": "上年費用 1000，其他收入 −35。", "q1:c": "客運收入 500。"}


def check(text, review=False):
    return ev.check_field(text, 2025, SOURCES, ["q1:a"], review=review)


@pytest.mark.parametrize("text", [
    "2024年第二季與2025Q2，Q1，10-Q，Form 10‑Q。",
    "合併營收 1250。營業利益 250。毛利率 20%。",
    "（1250－250）／250＝4", "250÷1250＝20%", "1250×20%＝250",
    "R－1250", "費用為1250−250", "（1250＞250）",
])
def test_supported(text):
    assert not check(text)["errors"]


@pytest.mark.parametrize("text", [
    "營收10", "營收1", "營收2024", "2024年營收2024", "Q1 成本 1", "10-Q 費用10",
    "營業利益 −250", "營業利益 250%", "毛利率 20", "營業利益 1250",
    "合併營收 250", "成本 1,251", "1250－250＝1250", "250＞1250",
    "1250÷0＝250", "1250＋9＝1259", "1250×20%＝1250", "1250−250＝1000。另有 1000",
    "1250÷250＝５１", "250-1250=-1001", "1250+1=1251", "250/250=1=2",
])
def test_reject(text):
    assert check(text)["errors"]


def test_citations_are_local_and_cannot_expand_draft():
    text = "q1:b 上年費用 1000，其他收入 −35。"
    assert check(text)["errors"]
    audit = check(text, True)
    assert not audit["errors"] and audit["links"]["-35"] == ["q1:b"]
    assert check("q1:b 費用 1250", True)["errors"]
    assert check("其他收入 −35", True)["errors"]
    assert check("q1:z 其他收入 −35", True)["errors"]
    assert check("q1:b 其他收入 35", True)["errors"]


@pytest.mark.parametrize("adapter", [ScenarioCodex, ScenarioLive])
def test_config(monkeypatch, adapter):
    monkeypatch.delenv("RESEARCH_EVIDENCE_VERIFICATION", raising=False)
    before = adapter().identity
    assert "evidence_verification" not in before
    monkeypatch.setenv("RESEARCH_EVIDENCE_VERIFICATION", "v21")
    engine = with_generation(adapter(), "v20")
    assert engine.identity["evidence_verification"] == "v21"
    assert engine.identity != before
    monkeypatch.setenv("RESEARCH_EVIDENCE_VERIFICATION", "unknown")
    with pytest.raises(ValueError):
        adapter()


def test_production_audit():
    engine = with_generation(Replay(), "v17")
    engine.identity["evidence_verification"] = "v21"
    r = build_report(Event.model_validate(read("costco.json")), engine)
    audit = r["competition"]
    assert audit["calls"] == 5
    assert audit["evidence_verification"]["profile"] == "v21"
    assert "10" in audit["flags"]["bull"]
    assert set(audit["accepted"]) == {"base", "bull"}


def test_frozen_decisions_and_controls():
    pytest.importorskip("tiktoken")
    from research.verification_v21 import replay
    data = replay.evaluate()
    assert data == json.loads(Path(replay.__file__).with_name("results.json").read_text())
    assert data["totals"]["drafts"] == 286
    n = data["totals"]["accepted"]
    assert n > 0
    for k, count in data["accepted_after_mutation"].items():
        assert count == (n if k in {"period_control", "true_equation", "correct_paragraph"} else 0)
