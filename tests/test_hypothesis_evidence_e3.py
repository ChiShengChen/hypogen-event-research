import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from benchmarks.hypothesis_evidence_e3 import Case, Finding, Replay, Step, dry_run, score


FIXTURES = Path(__file__).resolve().parents[1] / "docs/experiments/hypothesis-improvement/e3-fixtures.json"


def packet(case_id):
    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    return next(case for case in data["cases"] if case["id"] == case_id)


def test_e3_qualifies_fixture_routes_and_flags_wrong_scope_and_false_exclusion(tmp_path):
    summary = dry_run(tmp_path, FIXTURES)
    assert summary["synthetic"]["cases"] == 6
    assert summary["synthetic"]["traces"] == 16
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert manifest["model_calls_started"] == 0
    traces = {(row["case_id"], row["script"]): row for row in json.loads((tmp_path / "traces.json").read_text())}
    result = traces["E3-S01", "scope_then_disclosure"]
    assert [entry["useful"] for entry in result["actions"]] == [False, True]
    unsupported = traces["E3-S01", "wrong_scope_citation"]["score"]["hypotheses"]["h1"]
    assert unsupported["unsupported_resolution"] and not unsupported["unknown_evidence_ids"]
    incorrect = traces["E3-S05", "aggregate_false_exclusion"]["score"]
    assert incorrect["false_exclusions"] == 1
    assert not incorrect["correct_resolution_at_2"]


def test_e3_wait_advances_version_and_only_retrieval_reveals_the_excerpt():
    case = Case.model_validate(packet("E3-S04"))
    replay = Replay(case)
    first = replay.view()
    assert first["version"] == 1
    assert {entry["id"] for entry in first["evidence"]} == {"shipments:opening"}
    assert all(set(action) == {"id", "question", "available_at"} for action in first["actions"])
    check = Step(action="check", action_id="filing", rationale="查看公司正式財報。")
    too_early = Replay(case)
    assert too_early.apply(check) == {"status": "unavailable", "new_evidence_ids": []}
    assert score(case, case.reference, too_early.known)["hypotheses"]["h1"]["unknown_evidence_ids"] == ["shipments:filing"]

    wait = Step(action="wait", rationale="等到已排定的財報日。")
    assert replay.apply(wait)["new_evidence_ids"] == []
    second = replay.view()
    assert second["version"] == 2 and second["as_of"] > first["as_of"]
    assert second["evidence"] == first["evidence"]
    assert replay.apply(check)["new_evidence_ids"] == ["shipments:filing"]
    with pytest.raises(ValueError, match="兩次"):
        replay.apply(check)
    assert score(case, case.reference, replay.known)["correct_resolution_at_2"]


def test_e3_rejects_future_leaks_and_requires_both_recorded_premises():
    future = packet("E3-S04")
    future["initial_evidence_ids"].append("shipments:filing")
    with pytest.raises(ValidationError, match="初始包"):
        Case.model_validate(future)
    future["initial_evidence_ids"].pop()
    future["actions"][0]["available_at"] = future["cutoff"]
    with pytest.raises(ValidationError, match="尚未可得"):
        Case.model_validate(future)

    case = Case.model_validate(packet("E3-S03"))
    replay = Replay(case)
    replay.apply(Step(action="check", action_id="award", rationale="核對承購實體。"))
    conclusions = case.reference | {"h1": Finding(status="supported", evidence_ids=["power:award"], reason="取得簽約附件。")}
    scored = score(case, conclusions, replay.known)
    assert not scored["correct_resolution_at_2"]
    assert scored["hypotheses"]["h1"]["unsupported_resolution"]
    assert scored["hypotheses"]["h2"]["correct"]
