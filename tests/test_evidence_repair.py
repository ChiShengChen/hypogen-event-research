from copy import deepcopy
import json
from pathlib import Path

import pytest

from research.adaptive_generation.v17.replay import Replay, read
from research_app import evidence_repair as repair
from research_app.adapters import ScenarioLive, with_generation
from research_app.research import build_report
from research_app.schema import Event


def run(monkeypatch, *, text="合併營收 1897", duplicate=False, review=False, **settings):
    monkeypatch.setenv("RESEARCH_EVIDENCE_REPAIR", "on")
    for key, value in settings.items():
        monkeypatch.setenv("RESEARCH_REPAIR_" + key.upper(), str(value))
    engine = with_generation(Replay(), "v17")
    payload = read("costco.json")
    fee = next(d for d in payload["documents"] if d["id"] == "fee")
    fee["paragraphs"]["audit"] = "合併營收 1897，營業利益 317。"
    if duplicate:
        fee["paragraphs"]["extra"] = "合併營收 1897。"
    if review:
        engine.responses["review"]["items"][0]["check_now"] += "。" + text
    else:
        engine.responses["bull"]["case"]["conditions"][0] += "。" + text
    original = deepcopy(engine.responses)
    result = build_report(Event.model_validate(payload), engine)
    assert len(engine.calls) == 5 and engine.responses == original
    return result


def test_automatic_local_retrieval(monkeypatch):
    result = run(monkeypatch)
    audit = result["competition"]
    loop = audit["evidence_repair"]
    assert loop["retained"] == ["bull"] and loop["calls"] == 0
    assert 0 < loop["spent"] <= 3000
    card = next(g for g in result["stance_cases"] if g["stance"] == "bull")["cases"][0]
    assert "fee:audit" in card["evidence_ids"]
    assert "fee:audit" not in audit["drafts"]["bull"]["evidence_ids"]
    assert "本機證據修復" in result["markdown"]


def test_review_repair_does_not_expand_draft(monkeypatch):
    audit = run(monkeypatch, review=True)["competition"]
    assert "fee:audit" in audit["review"]["bull"]["check_now"]
    assert "fee:audit" not in audit["drafts"]["bull"]["evidence_ids"]
    assert audit["evidence_repair"]["retained"] == ["bull"]


@pytest.mark.parametrize("args", [
    {"text": "合併營收 1898"}, {"text": "營業利益 1897"}, {"text": "合併營收 −1897"},
    {"text": "合併營收 1897%"}, {"text": "合併營收 1897。1897－1897＝1897"},
    {"duplicate": True}, {"max_rounds": 0}, {"token_budget": 1}, {"local_retrieval": False},
    {"rewrite": False, "review": True},
])
def test_fail_closed(monkeypatch, args):
    audit = run(monkeypatch, **args)["competition"]
    assert "bull" not in audit["accepted"]
    assert "base" in audit["accepted"]
    assert "bear" not in audit["evidence_repair"]["attempts"]
    assert audit["evidence_repair"]["spent"] <= args.get("token_budget", 3000)


def test_time_filter_and_document_scope():
    row = dict(id="fee:cost", kind="disclosure", synthetic=False, quote="營業費用 319。",
               published_at="2024-06-01T00:00:00Z", obtained_at="2024-06-02T00:00:00Z")
    packet = dict(as_of="2024-06-03T00:00:00Z", evidence=[row])
    index = repair.index_sources(packet)
    assert repair.candidate("319", "營業費用 319", index, {"fee"}) == "fee:cost"
    assert repair.candidate("319", "營業費用 319", index, {"other"}) is None
    for change in (dict(synthetic=True), dict(kind="scenario"), dict(obtained_at="2024-06-04T00:00:00Z"),
                   dict(published_at="2024-06-04T00:00:00Z"), dict(obtained_at=None)):
        assert not repair.index_sources(dict(packet, evidence=[row | change]))


def test_settings(monkeypatch):
    monkeypatch.delenv("RESEARCH_EVIDENCE_REPAIR", raising=False)
    assert "evidence_repair" not in ScenarioLive().identity
    monkeypatch.setenv("RESEARCH_EVIDENCE_REPAIR", "on")
    assert ScenarioLive().identity["evidence_verification"] == "v21"
    for key, value in (("TOKEN_BUDGET", "-1"), ("MAX_ROUNDS", "6"), ("EXTERNAL_SEARCH", "on"),
                       ("NUMERICAL_VERIFICATION", "off"), ("REWRITE", "bad")):
        with monkeypatch.context() as m:
            m.setenv("RESEARCH_REPAIR_" + key, value)
            with pytest.raises(ValueError):
                ScenarioLive()


def test_offline_repair():
    pytest.importorskip("tiktoken")
    from research.evidence_repair import replay
    result = replay.evaluate()
    assert result == json.loads(Path(replay.__file__).with_name("results.json").read_text())
    assert result["totals"]["drafts"] == 286
    assert result["totals"]["before"] == 62
    assert result["totals"]["repaired"] > 0
    item = result["cases"]["2024-AAL/v7"]["attempts"]["wait"]
    assert "＝999" in item["rounds"][0]["edits"]["review.check_now"]


def test_signed_values_and_scoped_arithmetic():
    assert repair.clarify("本季合併營收−120") == "本季合併營收−120"
    assert repair.clarify("（本季 RPM－120）×單價") == "（本季 RPM－（120））×單價"
    a = "本年第一季成本風險。合併營業費用由上年 130 變為 145。"
    b = "第一季燃油費用上年 42，本年 38。"
    assert "＝19" in repair.expense_bridge(["d:a", "d:b"], {"d:a": a, "d:b": b})
    assert not repair.expense_bridge(["d:a", "x:b"], {"d:a": a, "x:b": b})
    assert not repair.expense_bridge(["d:a", "d:b"], {"d:a": a, "d:b": b.replace("第一", "第二")})
    assert "＝125" in repair.bridge(["d:a"], {"d:a": "去年第二季基準。合併營收 120，營業利益 -5。"})


def test_second_round_only_after_recheck(monkeypatch):
    monkeypatch.setenv("RESEARCH_EVIDENCE_REPAIR", "on")
    for limit in (1, 2):
        monkeypatch.setenv("RESEARCH_REPAIR_MAX_ROUNDS", str(limit))
        engine = with_generation(Replay(), "v17")
        payload = read("costco.json")
        fee = next(d for d in payload["documents"] if d["id"] == "fee")
        fee["paragraphs"]["audit"] = "RPM 71892。"
        patches = engine.responses["review"]["items"][0]["patches"]
        next(p for p in patches if p["field"] == "scale_basis_or_gap")["value"] = "（本季 RPM－71892）×單價"
        audit = build_report(Event.model_validate(payload), engine)["competition"]
        log = audit["evidence_repair"]["attempts"]["bull"]
        assert len(log["rounds"]) == limit
        assert ("bull" in audit["accepted"]) == (limit == 2)
        assert log["rounds"][0]["errors"] == ["71892"]
