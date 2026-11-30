from copy import deepcopy
from datetime import datetime, timedelta

import pytest

from benchmarks import hypothesis_improvement as experiment
from benchmarks.hypothesis_improvement_cases import load_archives
from research_app.business_linkage import LinkageFindings, validate_linkages
from research_app.research import company_key


def test_e0_preserves_missing_policy_and_the_published_v11_gap():
    rows = load_archives(experiment.REPO)
    assert len(rows) == 72 and len({row["event_id"] for row in rows}) == 24
    assert sum(row["provenance"]["reused"] for row in rows) == 8
    product = [row for row in rows if row["admission_policy"] == "product"]
    assert len(product) == 44 and all(row["admission_replay_matches_archive"] for row in product)
    assert all(row["admitted_candidates"] is None for row in rows if row["method"] == "astra")
    ranked = [row for row in rows if row["archive"] == "linkage-rank" and row["legacy_split"] == "holdout"
              and row["method"] == "ranked" and row["gold"]["positive"]]
    criteria = ("evidence", "mechanism", "financial_effect", "falsifier")
    assert len(ranked) == 4 and sum(row["legacy_exact"] for row in ranked) == 1
    assert sum(any(all(grade[key] for key in criteria) for grade in row["legacy_reviews"]) for row in ranked) == 3


def test_admission_audit_preserves_conditional_unknown_scale_and_rejects_bad_scope_and_time():
    report = {"target": "Alpha", "as_of": "2024-04-05T12:00:00Z", "horizon": "2024-06-30"}
    visible = {"quote": "Alpha 的 Origin 和 Affected、Beta 的 Channel。", "kind": "disclosure", "synthetic": False,
               "published_at": "2024-04-05T09:00:00Z", "obtained_at": "2024-04-05T10:00:00Z"}
    evidence = {
        "visible": visible, "future": visible | {"obtained_at": "2024-04-05T13:00:00Z"},
        "synthetic": visible | {"synthetic": True},
    }
    first = {
        "linked_stance": "bull", "scope": "internal", "origin_business": "Origin",
        "origin_evidence_ids": ["visible"], "affected_company": "Alpha", "affected_business": "Affected",
        "affected_evidence_ids": ["visible"], "mechanism": "若有移轉，額外訂單可能增加出貨",
        "baseline": "原分配", "condition": "需先取得可歸屬訂單，尚無公告",
        "financial_effect": "營收可能增加，規模未知", "alternative_explanation": "生產效率改善",
        "metric": "可歸屬訂單", "observation_period": "同一財季", "public_source": "公司財報",
        "deadline": "2024-06-30", "prediction": "具名確認有淨移轉", "invalidation": "具名確認無淨移轉",
    }
    draft = LinkageFindings(business_linkages=[
        first,
        first | {"affected_evidence_ids": ["future", "synthetic"], "deadline": "2024-07-01"},
        first | {"affected_company": "Gamma", "scope": "counterparty", "affected_business": "Channel"},
    ], business_linkage_gap=None)
    audit = []
    result = validate_linkages(draft, report, evidence, company_key, audit=audit)
    assert result == validate_linkages(draft, report, evidence, company_key)
    assert result[0] == [first]
    assert audit[0]["admitted"]
    assert set(audit[1]["rejection_reasons"]) == {
        "duplicate_mechanism_key", "ineligible_or_missing_evidence", "deadline_after_horizon",
    }
    assert audit[1]["unavailable_evidence_ids"] == ["future", "synthetic"]
    assert audit[2]["rejection_reasons"] == ["counterparty_name_absent"]
    assert evidence["synthetic"]["synthetic"] is True


def test_offline_pipeline_binds_requests_blinds_output_and_keeps_replay_cost_zero(tmp_path, monkeypatch):
    def no_model(*args, **kwargs):
        raise AssertionError("model calls are outside the offline work order")

    monkeypatch.setattr(experiment.adapters.Codex, "_call", no_model)
    monkeypatch.setattr(experiment.equal, "attempt", no_model)
    manifest = experiment.seal(tmp_path, experiment.DEFAULT_CONFIG)
    manifest, data = experiment.load(tmp_path)
    plan = experiment.dry_run(tmp_path, manifest, data)
    assert plan["planned_calls"] == {"generation": 36, "selection": 24, "total": 60}
    assert len({row["attempt_id"] for row in plan["generation_attempts"].values()}) == 36
    assert len({attempt for pair in plan["selection_attempts"].values() for attempt in pair.values()}) == 24
    assert all("stance_cases" in request["schema"]["properties"] for request in data["generation-requests"].values())
    assert plan["model_calls_started"] == 0
    pools = experiment.build_pools(tmp_path, manifest, data)
    initial = experiment.select(tmp_path, manifest, data)
    assert len(initial["ledger"]) == 36
    assert sum(row["status"] == "awaiting_receipt" for row in initial["ledger"]) == 24
    requests = experiment.read(tmp_path / "selector-requests.json")
    key, pair = next((key, pair) for key, pair in requests.items() if pair["generic_rank"]["input"]["candidates"])
    s1, s2 = pair["generic_rank"], pair["target_bridge"]
    assert s1["input"] == s2["input"] and s1["pool_sha256"] == s2["pool_sha256"]
    assert s1["request_sha256"] != s2["request_sha256"]
    assert all("ranking_reason" not in row.get("content", row) for row in s1["input"]["candidates"])
    alias = s1["input"]["candidates"][0]["candidate_id"]
    receipt = {"request_sha256": s1["request_sha256"], "pool_sha256": s1["pool_sha256"],
               "response": {"candidate_ids": [alias]}}
    receipts = tmp_path / "demo-receipts"
    receipts.mkdir()
    experiment.journal.atomic(receipts / f"{key}-generic_rank.json", receipt)
    replayed = experiment.select(tmp_path, manifest, data, receipts)
    assert experiment.select(tmp_path, manifest, data) == replayed
    assert replayed["cases"][key]["methods"]["generic_rank"]["selected_ids"] == [s1["candidate_id_map"][alias]]
    assert replayed["model_calls_started"] == 0
    assert experiment.load_selection(tmp_path, manifest, data) == replayed
    pool = pools["cases"][key]["pool"]
    with pytest.raises(ValueError):
        experiment.replay_selection(pool, s1, receipt | {"response": {"candidate_ids": ["H-000000000000"]}})
    with pytest.raises(ValueError):
        experiment.replay_selection(pool, s1, receipt | {"response": {"candidate_ids": [alias, alias]}})
    altered = deepcopy(pool)
    altered["candidates"][0]["content"]["financial_effect"] = "foreign content"
    with pytest.raises(ValueError):
        experiment.select_round_robin(altered)

    experiment.export_review(tmp_path, data["archives"], pools=pools["cases"])
    experiment.report(tmp_path, data["archives"], manifest, selection=replayed)
    assert (tmp_path / "e0-report.md").is_file()
    assert (tmp_path / "blind-review" / "cards.json").is_file()
    assert (tmp_path / "review-key.restricted.json").is_file()


def test_offline_receipts_preserve_interrupted_and_technical_failures(tmp_path):
    case_ids = experiment.load_config(experiment.DEFAULT_CONFIG)["archive_dev_cases"]
    config = experiment.load_config(experiment.DEFAULT_CONFIG)
    specs = experiment.archive_case_specs(experiment.REPO, case_ids)
    case, request = experiment.capture_case(specs[0], config, external=False)
    invalid = deepcopy(specs[0])
    document = invalid["event"]["documents"][0]
    future = datetime.fromisoformat(invalid["event"]["as_of"]) + timedelta(days=1)
    document["obtained_at"] = future.isoformat()
    with pytest.raises(ValueError, match="截止日後"):
        experiment.capture_case(invalid, config, external=False)
    receipts = tmp_path / "incoming"
    receipts.mkdir()
    assignment = {"trial_id": "trial-g1", "attempt_id": "execution-g1", "request_sha256": request["request_sha256"]}
    received = assignment | {"execution": "codex_cli", "status": "running"}
    path = receipts / "trial-g1.json"
    experiment.journal.atomic(path, received)
    first = experiment.receipt_trial(tmp_path, receipts, assignment, case)
    assert first["status"] == "interrupted" and first["started"]
    assert experiment.receipt_trial(tmp_path, None, assignment, case) == first
    experiment.journal.atomic(path, received | {"status": "timeout"})
    second = experiment.receipt_trial(tmp_path, receipts, assignment, case)
    assert second["status"] == "timeout" and second["raw_candidates"] is None
    assert experiment.receipt_trial(tmp_path, None, assignment, case) == second
    experiment.journal.atomic(path, received | {"status": "completed", "response": {}})
    with pytest.raises(ValueError, match="已封存"):
        experiment.receipt_trial(tmp_path, receipts, assignment, case)

    fixture = experiment.read(experiment.REPO / "docs/linkage-rank/raw/jobs/P-01-ranked/answer.json")
    assert "stance_cases" not in fixture
    fixture = fixture | {"stance_cases": []}
    second_assignment = assignment | {"trial_id": "trial-g2", "attempt_id": "execution-g2"}
    completed = second_assignment | {"execution": "codex_cli", "status": "completed", "response": fixture}
    completed_path = receipts / "trial-g2.json"
    experiment.journal.atomic(completed_path, completed | {"execution": "fixture"})
    with pytest.raises(ValueError, match="Codex CLI"):
        experiment.receipt_trial(tmp_path, receipts, second_assignment, case)
    experiment.journal.atomic(completed_path, completed)
    replayed = experiment.receipt_trial(tmp_path, receipts, second_assignment, case)
    assert replayed["status"] == "completed"
    assert replayed["raw_candidates"][0]["content"] == fixture["business_linkages"][0]
    assert replayed["admitted_candidates"] == replayed["selected_candidates"]
    assert experiment.receipt_trial(tmp_path, None, second_assignment, case) == replayed
