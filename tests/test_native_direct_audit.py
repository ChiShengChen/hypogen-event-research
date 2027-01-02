"""Mock-only control-flow tests. Temporary answers are never study observations."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess

import pytest

from research.hypogen2.native_direct_audit import harness as h
from research_app import adapters, briefs
from research_app import product_revenue, tw_open_data


FINAL = {"brief": "A synthetic unit-test final, not an observed native answer.", "sources": [], "unread": [], "searches": 0, "opens": 0}
REAL_RUNTIME_PROBE = h.probe_native_runtime


def ready():
    return {"status": "ready_local_checks", "reason": None, "model_calls": 0, "provider_access": "not_tested", "requested_model": "test-model"}


def receipt(*, status="success", present=True):
    return {"status": status, "answer_present": present, "requested_model": "test-model", "observed_model": None,
            "cli_version": "codex-cli 1.2.3", "usage": {}, "web": {},
            "final_output": deepcopy(FINAL) if status == "success" else None,
            "failure": None if status == "success" else {"category": "timeout", "message": "PRIVATE_DEBUG_MUST_NOT_BE_SAVED"},
            "reasoning": "PRIVATE_REASONING_MUST_NOT_BE_SAVED", "auth": "PRIVATE_AUTH_MUST_NOT_BE_SAVED"}


@pytest.fixture(autouse=True)
def no_real_native_probe(monkeypatch):
    """No harness test is allowed to launch the real provider, even accidentally."""
    monkeypatch.setenv("RESEARCH_MODE", "codex")
    monkeypatch.setenv("RESEARCH_CODEX_MODEL", "test-model")
    def simulated(adapter=None):
        return {"status": "success", "reason": None, "attempts": 1,
                "execution": h.safe_execution(receipt() | {"final_output": {"reply": h.PROBE_REPLY}})}
    monkeypatch.setattr(h, "probe_native_runtime", simulated)


@pytest.fixture
def manifest(tmp_path):
    frozen = datetime.now(timezone.utc) - timedelta(seconds=2)
    captured = (frozen - timedelta(seconds=1)).isoformat()
    cases = []
    for i in range(12):
        sources = []
        for j, role in enumerate(("event", "baseline")):
            path = tmp_path / "sources" / f"test_{i}_{j}.txt"
            path.parent.mkdir(exist_ok=True)
            path.write_text(f"Synthetic test source {i}/{j}; not an actual filing.", encoding="utf-8")
            sources.append({"id": f"S{j}", "url": f"https://issuer-{i}.example/{role}", "primary": True,
                            "role": role, "captured_at": captured, "snapshot": str(path.relative_to(tmp_path)), "sha256": h.digest(path)})
        cases.append({"case_id": f"TEST{i:02}", "issuer": f"Synthetic issuer {i}", "stratum": h.STRATA[i // 3],
                      "event_date": frozen.date().isoformat(), "freshness_checked": True,
                      "request": {"text": f"Synthetic unit-test event {i}"}, "sources": sources})
    path = tmp_path / "cases.json"
    h.put(path, {"schema_version": 1, "run_kind": "native_live", "frozen_at": frozen.isoformat(), "cases": cases})
    return path


@pytest.fixture
def writes(monkeypatch):
    calls = []
    def writer(request, adapter):
        calls.append(request)
        return deepcopy(FINAL) | {"execution": receipt(), "debug": "PRIVATE_PRODUCT_DEBUG"}
    monkeypatch.setattr(briefs, "write", writer)
    return calls


def generated(manifest, output):
    return h.run(manifest, output=output, probe=ready, adapter=adapters.Codex())


def audits_for(output):
    state = h.read(output / "run.json")
    return {"manifest_sha256": state["manifest_sha256"], "cases": [
        {"case_id": r["case_id"], "answer_sha256": r["answer_sha256"], "status": "complete",
         "original_sources_checked": True, "claims_total": 1, "claims_checked": 1, "unverifiable_claims": 0,
         "reviewers": [{"id": "reviewer-1", "status": "complete", "finding_ids": []},
                       {"id": "reviewer-2", "status": "complete", "finding_ids": []}], "adjudications": []}
        for r in state["cases"]]}


def material(row, number, *, root=None):
    finding = f"f{number}"
    row["reviewers"][0]["finding_ids"].append(finding)
    row["adjudications"].append({"finding_id": finding, "verdict": "material", "adjudicator": "adjudicator-3",
                                 "source_id": "S0", "source_location": "table 1", "rationale": "Test adjudication.",
                                 "root_error_id": root or f"e{number}", "impact": "Changes the test magnitude."})


def test_no_manifest_is_not_started_and_never_generates(tmp_path, writes):
    result = h.run(output=tmp_path / "out", probe=ready, adapter=adapters.Codex())
    assert result["status"] == "not_started" and result["selected_cases"] == 0
    assert result["unselected_cases"] == 12 and result["native_completed"] == 0 and not writes
    assert result["gate"] is result["material_errors"] is result["affected_cases"] is None


def test_short_manifest_and_missing_originals_block_generation(manifest, tmp_path, writes):
    body = h.read(manifest)
    body["cases"].pop()
    h.put(manifest, body)
    result = generated(manifest, tmp_path / "out")
    assert result["status"] == "blocked_manifest" and not writes


def test_a_url_without_an_original_snapshot_cannot_pass(manifest, tmp_path, writes):
    body = h.read(manifest)
    (manifest.parent / body["cases"][0]["sources"][0]["snapshot"]).unlink()
    result = generated(manifest, tmp_path / "out")
    assert result["reason"] == "original_source_snapshot_missing" and not writes


def test_blocked_native_access_consumes_zero_cases(manifest, tmp_path, writes):
    result = h.run(manifest, output=tmp_path / "out", probe=lambda: {"status": "blocked", "reason": "read_only_filesystem"})
    assert result["status"] == "blocked_native_access"
    assert result["selected_cases"] == result["not_started"] == 12
    assert result["attempts"] == result["native_completed"] == 0 and not writes
    assert result["gate"] is None


def test_local_preflight_does_not_keep_cli_auth_or_debug_output(tmp_path):
    executable = tmp_path / "codex"
    executable.write_text("unit test executable")
    calls = []
    def runner(args, **kwargs):
        calls.append(args)
        text = "codex-cli 1.2.3" if args[-1] == "--version" else "PRIVATE_AUTH_AND_DEBUG"
        return subprocess.CompletedProcess(args, 0, text, "PRIVATE_STDERR")
    result = h.native_preflight(env={"RESEARCH_MODE": "codex", "RESEARCH_CODEX_MODEL": "test-model"}, which=lambda _: str(executable), runner=runner)
    assert result["status"] == "ready_local_checks" and result["provider_access"] == "not_tested"
    assert len(calls) == 3 and calls[-1][-2:] == ["exec", "--help"]
    assert "PRIVATE" not in json.dumps(result) and result["model_calls"] == 0
    def fails(args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "EROFS PRIVATE_AUTH")
    failure = h.native_preflight(env={"RESEARCH_MODE": "codex", "RESEARCH_CODEX_MODEL": "test-model"}, which=lambda _: str(executable), runner=fails)
    assert failure["reason"] == "read_only_filesystem" and "PRIVATE" not in json.dumps(failure)


def test_local_readiness_is_not_runtime_readiness(manifest, tmp_path):
    result = h.preflight(manifest, output=tmp_path / "out", probe=ready)
    assert result["status"] == "ready_local_checks" and result["probe_attempts"] == 0
    assert result["reason"] == "runtime_probe_required"


def test_runtime_failure_blocks_all_twelve_before_research(manifest, tmp_path, writes, monkeypatch):
    failure = {"status": "failed", "attempts": 1, "reason": "read_only_filesystem",
               "execution": h.safe_execution(receipt(status="failed", present=False) | {"failure": {"category": "read_only_filesystem"}})}
    monkeypatch.setattr(h, "probe_native_runtime", lambda adapter=None: failure)
    result = generated(manifest, tmp_path / "out")
    assert result["status"] == "blocked_native_access" and result["not_started"] == 12
    assert result["attempts"] == result["native_completed"] == 0 and result["probe_attempts"] == 1 and not writes
    assert result["gate"] is result["material_errors"] is None


def test_runtime_probe_without_cases_never_invents_a_case(tmp_path):
    output = tmp_path / "out"
    result = h.preflight(probe=ready, probe_native=True, output=output)
    assert result["status"] == "not_started" and result["selected_cases"] == 0 and result["probe_attempts"] == 1
    summary = h.summarize(output=output)
    assert summary["native_completed"] == summary["selected_cases"] == 0 and summary["probe_attempts"] == 1


def test_cli_runtime_failure_without_manifest_is_blocked_and_keeps_zero_cases(tmp_path, monkeypatch, capsys):
    from research.hypogen2.native_direct_audit.__main__ import main
    monkeypatch.setattr(h, "native_preflight", ready)
    failure = {"status": "failed", "reason": "read_only_filesystem", "attempts": 1,
               "execution": h.safe_execution(receipt(status="failed", present=False) | {"failure": {"category": "read_only_filesystem"}})}
    monkeypatch.setattr(h, "probe_native_runtime", lambda adapter=None: failure)
    output = tmp_path / "out"
    code = main(["preflight", "--probe-native", "--output", str(output)])
    report = json.loads(capsys.readouterr().out)
    assert code == 2 and report["status"] == "blocked_native_access" and report["selected_cases"] == 0
    assert report["research_attempts"] == 0 and report["probe_attempts"] == 1
    monkeypatch.setattr(h, "current_code_hashes", lambda: pytest.fail("a no-manifest probe has no study freeze"))
    summary = h.summarize(output=output)
    assert summary["status"] == "blocked_native_access" and summary["native_completed"] == 0 and summary["gate"] is None


def test_no_implicit_native_model_is_selected():
    result = h.native_preflight(env={"RESEARCH_MODE": "codex"}, which=lambda _: pytest.fail("must not launch CLI"))
    assert result["reason"] == "explicit_native_model_required"


def test_known_failure_categories_are_preserved_without_private_messages():
    from research_app.codex_receipts import FAILURES
    for category in FAILURES:
        raw = receipt(status="failed", present=False) | {"failure": {"category": category, "message": "PRIVATE_LOG"}}
        result = h.safe_execution(raw)
        assert result["failure"] == {"category": category} and "PRIVATE" not in json.dumps(result)


def test_runtime_probe_uses_scoped_receipts_and_literal_response(monkeypatch):
    calls = []
    def generate(self, schema, instruction, data):
        calls.append((schema, instruction, data))
        self.call_receipts.append(receipt() | {"final_output": {"reply": h.PROBE_REPLY}})
        return schema(reply=h.PROBE_REPLY)
    monkeypatch.setattr(adapters.Codex, "_generate", generate)
    result = REAL_RUNTIME_PROBE(adapters.Codex())
    assert result["status"] == "success" and result["attempts"] == 1 and len(calls) == 1
    assert "Do not use tools" in calls[0][1] and "PRIVATE" not in json.dumps(result)


@pytest.mark.parametrize("kind", ["fixture", "replay"])
def test_fixture_and_replay_are_excluded(manifest, tmp_path, writes, kind):
    body = h.read(manifest)
    body["run_kind"] = kind
    h.put(manifest, body)
    result = generated(manifest, tmp_path / "out")
    assert result["status"] == "blocked_non_native" and result["native_completed"] == 0 and not writes


def test_ordinary_adapter_cannot_pose_as_native(manifest, tmp_path, writes):
    class Fake:
        identity = {"mode": "codex"}
    result = h.run(manifest, output=tmp_path / "out", probe=ready, adapter=Fake())
    assert result["status"] == "blocked_non_native" and not writes


def test_finished_answers_are_not_redrawn_and_unreviewed_is_not_zero(manifest, tmp_path, writes):
    output = tmp_path / "out"
    result = generated(manifest, output)
    assert result["generation_complete"] and result["native_completed"] == 12
    assert result["status"] == "awaiting_audit" and result["material_errors"] is None and result["gate"] is None
    generated(manifest, output)
    assert len(writes) == 12
    assert not any("PRIVATE" in p.read_text() for p in output.rglob("*.json"))


@pytest.mark.parametrize("presence,expected_calls,unstarted", [(False, 2, 11), (None, 1, 11), (True, 12, 0)])
def test_retry_requires_confirmed_no_answer_and_is_bounded(manifest, tmp_path, monkeypatch, presence, expected_calls, unstarted):
    calls = []
    def writer(request, adapter):
        calls.append(request)
        if request["text"].endswith(" 0"):
            exc = adapters.AdapterError("PRIVATE_EXCEPTION_BODY")
            exc.execution = receipt(status="failed", present=presence)
            raise exc
        return deepcopy(FINAL) | {"execution": receipt()}
    monkeypatch.setattr(briefs, "write", writer)
    output = tmp_path / "out"
    result = generated(manifest, output)
    assert len(calls) == expected_calls and result["not_started"] == unstarted and result["failed"] == 1
    assert result["gate"] is None and not any("PRIVATE" in p.read_text() for p in output.rglob("*.json"))


def test_one_empty_attempt_may_succeed_on_the_single_retry(manifest, tmp_path, monkeypatch):
    calls = []
    def writer(request, adapter):
        calls.append(request)
        if len(calls) == 1:
            exc = adapters.AdapterError("not saved")
            exc.execution = receipt(status="failed", present=False)
            raise exc
        return deepcopy(FINAL) | {"execution": receipt()}
    monkeypatch.setattr(briefs, "write", writer)
    result = generated(manifest, tmp_path / "out")
    assert result["native_completed"] == 12 and len(calls) == result["attempts"] == 13


def test_absent_receipt_excludes_a_saved_answer(manifest, tmp_path, monkeypatch):
    monkeypatch.setattr(briefs, "write", lambda *args: deepcopy(FINAL))
    result = generated(manifest, tmp_path / "out")
    assert result["unverified_execution"] == 12 and result["native_completed"] == 0 and result["gate"] is None


@pytest.mark.parametrize("errors,affected,decision", [(0, 0, "stop_checker_expansion"), (2, 2, "stop_checker_expansion"),
                                                        (3, 1, "case_specific_only"), (3, 2, "eligible_for_16_case_design")])
def test_gate_needs_all_twelve_audits(manifest, tmp_path, writes, errors, affected, decision):
    output = tmp_path / "out"
    generated(manifest, output)
    audit = audits_for(output)
    for n in range(errors):
        material(audit["cases"][n % affected], n)
    h.put(output / "audits.json", audit)
    result = h.summarize(output=output)
    assert result["audit_complete"] and result["material_errors"] == errors and result["affected_cases"] == affected
    assert result["gate"]["decision"] == decision
    audit["cases"].pop()
    h.put(output / "audits.json", audit)
    missing = h.summarize(output=output)
    assert missing["audited_cases"] == 11 and missing["gate"] is missing["material_errors"] is None


def test_a_finding_by_either_reviewer_must_be_adjudicated(manifest, tmp_path, writes):
    output = tmp_path / "out"
    generated(manifest, output)
    audit = audits_for(output)
    row = audit["cases"][0]
    row["reviewers"][1]["finding_ids"].append("not-resolved")
    h.put(output / "audits.json", audit)
    result = h.summarize(output=output)
    assert result["audited_cases"] == 11 and result["gate"] is result["material_errors"] is None


def test_repeated_root_error_is_counted_once_and_tampering_invalidates_it(manifest, tmp_path, writes):
    output = tmp_path / "out"
    generated(manifest, output)
    audit = audits_for(output)
    material(audit["cases"][0], 1, root="same-root")
    material(audit["cases"][0], 2, root="same-root")
    h.put(output / "audits.json", audit)
    assert h.summarize(output=output)["material_errors"] == 1
    (output / "answers" / "TEST00.json").write_text("changed")
    result = h.summarize(output=output)
    assert result["native_completed"] == 11 and result["gate"] is result["material_errors"] is None


def test_missing_sources_after_generation_cannot_yield_a_clean_audit(manifest, tmp_path, writes):
    output = tmp_path / "out"
    generated(manifest, output)
    h.put(output / "audits.json", audits_for(output))
    (manifest.parent / h.read(manifest)["cases"][0]["sources"][0]["snapshot"]).unlink()
    result = h.summarize(output=output)
    assert result["status"] == "blocked_original_sources" and result["gate"] is None


@pytest.mark.parametrize("change", ["model", "reasoning_effort", "call_timeout", "token_efficiency"])
def test_partial_run_cannot_resume_under_changed_native_settings(manifest, tmp_path, monkeypatch, change):
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "off")
    calls = []
    def writer(request, adapter):
        calls.append(request)
        if request["text"].endswith(" 1"):
            exc = adapters.AdapterError("synthetic empty transport failure")
            exc.execution = receipt(status="failed", present=False)
            raise exc
        return deepcopy(FINAL) | {"execution": receipt()}
    monkeypatch.setattr(briefs, "write", writer)
    output = tmp_path / "out"
    initial = generated(manifest, output)
    assert initial["native_completed"] == 1 and initial["failed"] == 1 and initial["not_started"] == 10
    state_bytes = (output / "run.json").read_bytes()
    preflight_bytes = (output / "preflight.json").read_bytes()
    frozen = h.read(output / "run.json")["native_settings"]
    assert frozen["requested_model"] == "test-model" and frozen["reasoning_effort"] is None
    kwargs = {}
    probe = ready
    if change == "model":
        monkeypatch.setenv("RESEARCH_CODEX_MODEL", "other-test-model")
        probe = lambda: ready() | {"requested_model": "other-test-model"}
    elif change == "token_efficiency":
        monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "on")
    else:
        kwargs[change] = "high" if change == "reasoning_effort" else 180
    monkeypatch.setattr(h, "probe_native_runtime", lambda *args: pytest.fail("changed settings must block before a new runtime probe"))
    with pytest.raises(h.AuditInputError, match="native_settings_changed_since_run_started"):
        h.run(manifest, output=output, probe=probe, adapter=adapters.Codex(**kwargs))
    assert len(calls) == 3  # One completed case plus the one allowed empty retry for case two.
    assert (output / "run.json").read_bytes() == state_bytes
    assert (output / "preflight.json").read_bytes() == preflight_bytes


def test_unknown_identity_fields_are_rejected_not_saved(manifest, tmp_path, writes, monkeypatch):
    engine = adapters.Codex()
    engine.identity["api_key"] = "PRIVATE_IDENTITY_VALUE"
    monkeypatch.setattr(h, "probe_native_runtime", lambda *args: pytest.fail("unsupported identity must block before probe"))
    output = tmp_path / "out"
    with pytest.raises(h.AuditInputError, match="unsupported_native_identity_fields"):
        h.run(manifest, output=output, probe=ready, adapter=engine)
    assert not writes and not any("PRIVATE_IDENTITY_VALUE" in p.read_text() for p in output.rglob("*.json"))


@pytest.mark.parametrize("component", ["briefs", "adapters", "codex_receipts", "harness", "protocol"])
def test_summary_does_not_apply_current_gate_to_changed_code_or_protocol(manifest, tmp_path, writes, monkeypatch, component):
    output = tmp_path / "out"
    generated(manifest, output)
    h.put(output / "audits.json", audits_for(output))
    assert h.summarize(output=output)["gate"]["decision"] == "stop_checker_expansion"
    frozen = h.current_code_hashes()
    monkeypatch.setattr(h, "current_code_hashes", lambda: frozen | {component: "changed-for-this-test"})
    result = h.summarize(output=output)
    assert result["status"] == "blocked_code_protocol" and result["frozen_code_matches"] is False
    assert result["native_completed"] == result["attempts"] == 12 and result["failed"] == 0
    assert result["generation_complete"] and result["audit_complete"] is False
    assert result["gate"] is result["material_errors"] is result["affected_cases"] is None


def test_existing_study_without_code_freeze_cannot_produce_a_gate(manifest, tmp_path, writes):
    output = tmp_path / "out"
    generated(manifest, output)
    h.put(output / "audits.json", audits_for(output))
    state = h.read(output / "run.json")
    del state["code_sha256"]
    h.put(output / "run.json", state)
    result = h.summarize(output=output)
    assert result["status"] == "blocked_code_protocol" and result["native_completed"] == 12
    assert result["gate"] is result["material_errors"] is result["affected_cases"] is None


@pytest.mark.parametrize("module", [tw_open_data, product_revenue])
def test_source_reader_change_blocks_audit_and_resume(manifest, tmp_path, writes, monkeypatch, module):
    """Changes in official-data readers can change the next model's input."""
    output = tmp_path / "out"
    generated(manifest, output)
    h.put(output / "audits.json", audits_for(output))
    assert h.summarize(output=output)["gate"]["decision"] == "stop_checker_expansion"
    replacement = tmp_path / (module.__name__.split(".")[-1] + ".py")
    replacement.write_text("# modified source reader\n", encoding="utf-8")
    monkeypatch.setattr(module, "__file__", str(replacement))
    summary = h.summarize(output=output)
    assert summary["status"] == "blocked_code_protocol"
    assert summary["gate"] is summary["material_errors"] is None
    monkeypatch.setattr(h, "probe_native_runtime", lambda *args: pytest.fail("changed reader must block before runtime probe"))
    with pytest.raises(h.AuditInputError, match="product_or_protocol_changed_since_run_started"):
        h.run(manifest, output=output, probe=ready, adapter=adapters.Codex())
