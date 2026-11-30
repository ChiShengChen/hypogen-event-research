from pathlib import Path

import pytest

from benchmarks import hypothesis_evidence_e3 as environment
from benchmarks import hypothesis_evidence_e3_live as pilot
from benchmarks import hypothesis_improvement as files


def case(ident):
    row = next(item for item in files.read(pilot.FIXTURES)["cases"] if item["id"] == ident)
    return environment.Case.model_validate(row)


def test_e3_voc_is_deterministic_given_estimates_and_carries_a_stop_option():
    session = environment.Replay(case("E3-S01"))
    choices = pilot.packet(session, [])["action_options"]
    response = pilot.CaseReply(
        case_id=session.case.id, conclusions=[], preferred_action="check:peer", reason="以同業公告檢查可比性",
        estimates=[pilot.Estimate(option_id="check:allocation", probability_percent=80, gain_percent=50, reason="同一公司的資金核撥"),
                   pilot.Estimate(option_id="check:peer", probability_percent=40, gain_percent=10, reason="僅補產業背景")],
    )
    assert pilot.choose("Q0", choices, response)[0] == "reflect"
    assert pilot.choose("Q1", choices, response)[0] == "check:peer"
    picked, reason, values = pilot.choose("Q2", choices, response)
    assert picked == "check:allocation"
    assert reason == "同一公司的資金核撥"
    assert values == {"check:allocation": .3, "check:peer": -.06}
    assert pilot.choose("Q2", choices, response.model_copy(update={"estimates": []}))[0] == "stop"


def test_e3_live_wait_prices_both_steps_and_never_reveals_unrequested_evidence():
    session = environment.Replay(case("E3-S04"))
    before = pilot.packet(session, [])
    assert [row["id"] for row in before["evidence"]] == ["shipments:opening"]
    assert [row["id"] for row in before["action_options"]] == ["wait"]
    assert before["action_options"][0]["cost"] == pytest.approx(.15)
    assert "reference" not in before and "evidence_id" not in before["actions"][0]
    reply = pilot.CaseReply(case_id=session.case.id, conclusions=[], preferred_action="wait", reason="等到財報發布",
                            estimates=[pilot.Estimate(option_id="wait", probability_percent=80, gain_percent=80, reason="等到封存披露")])
    action = pilot.step_session(session, "Q2", before["action_options"], reply)
    assert action["receipt"] == {"status": "advanced_cutoff", "new_evidence_ids": []}
    after = pilot.packet(session, [action])
    assert after["version"] == 2 and after["evidence"] == before["evidence"]
    assert [row["id"] for row in after["action_options"]] == ["check:filing"]


def test_e3_archival_packet_is_independent_and_strict_model_schema_has_no_optional_properties():
    path = Path(__file__).resolve().parents[1] / "docs/experiments/hypothesis-improvement/e3-archival-cases.json"
    raw = files.read(path)
    archived = [environment.Case.model_validate(row) for row in raw["cases"]]
    assert len(archived) == 6 and {item.track for item in archived} == {"archival"}
    assert len({item.evidence[0].source for item in archived}) == 6
    assert all(set(item.initial_evidence_ids).isdisjoint(
        {ident for row in item.reference.values() for ident in row.evidence_ids}
    ) for item in archived)
    assert files.file_hash(path.parents[2] / "guidance-arithmetic/pilot-v1/cases.json") == raw["source_archive_sha256"]
    schema = pilot.BatchReply.model_json_schema()
    for item in [schema, *schema["$defs"].values()]:
        if "properties" in item:
            assert set(item["properties"]) == set(item["required"])
