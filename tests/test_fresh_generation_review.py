"""Fabricated software fixtures only: these are NOT model experiment scores."""

from copy import deepcopy
import json

import pytest

from benchmarks import fresh_generation_core as core
from benchmarks import fresh_generation_review as review


def dataset(count=1):
    cases, receipts, notes = [], [], {}
    for index in range(1, count + 1):
        ident = f"FIX-{index}"
        evidence = [
            {"id": "e0", "source": "https://source.invalid/initial", "quote": "虛構公司宣布產線計畫，尚未說明啟動情況。",
             "synthetic": True, "available_at": "2025-01-01T12:00:00Z"},
            {"id": "e1", "source": "https://source.invalid/operations", "quote": "虛構產線已啟動，尚無可比較的單位成本資料。",
             "synthetic": True, "available_at": "2025-01-02T12:00:00Z"},
            {"id": "e2", "source": "https://source.invalid/address", "quote": "虛構公司的地址未變；本頁不提供產線啟動資料。",
             "synthetic": True, "available_at": "2025-01-02T12:00:00Z"},
        ]
        cases.append({"id": ident, "target": "虛構公司", "track": "synthetic",
            "question": "評估虛構產線事件的營運影響及仍需查明的條件。",
            "cutoff": "2025-01-03T12:00:00Z", "horizon_end": "2025-01-10T12:00:00Z",
            "task_targets": [{"id": "t1", "claim": "虛構產線已啟動。"}],
            "task_reference": {"t1": {"status": "supported", "evidence_ids": ["e1"], "reason": "明確的虛構測試參照。"}},
            "evidence": evidence, "initial_evidence_ids": ["e0"],
            "actions": [{"id": "operations", "question": "查核產線啟動狀態", "available_at": "2025-01-02T12:00:00Z", "evidence_id": "e1"},
                        {"id": "address", "question": "查核公司地址", "available_at": "2025-01-02T12:00:00Z", "evidence_id": "e2"}],
            "wait_bindings": [],
            "review_eligibility": {"quality_required": True, "question_required": True,
                                   "quality_reason": "虛構軟體測試要求候選。", "question_reason": "虛構軟體測試要求追問。"}})
        notes[ident] = {"private_marker": "not a real source or research judgment"}
        for item in evidence:
            receipts.append({"case_id": ident, "evidence_id": item["id"], "url": item["source"],
                "published_at": "2025-01-01T00:00:00Z", "retrieved_at": "2025-02-01T00:00:00Z",
                "excerpt_sha256": core.excerpt_digest(item["quote"]), "availability_basis": "synthetic_fixture",
                "retrieval_ref": "synthetic-test", "source_title": "Fictional software fixture"})
    return {"version": 1, "scope": "synthetic_fixture", "cases": cases, "receipts": receipts, "case_notes": notes}


def candidate(index):
    return {"id": f"h{index}", "case": {"title": f"虛構機制 {index}", "stance": ("bull", "base", "bear")[index - 1],
        "driver": "產線啟動", "conditions": ["同口徑資料可取得時"],
        "mechanism": f"虛構測試機制 {index} 可能改變單位成本。", "financial_metric": "單位成本",
        "direction": "unknown", "scale_basis_or_gap": "缺少量級資料", "baseline": "同口徑前期成本",
        "public_metric": "單位成本", "public_source": "提供的虛構來源", "observation_period": "2025 年 1 月",
        "review_by": "2025-01-09", "prediction": "若成本下降，才支持此局部效應。",
        "falsifier": "同口徑成本上升會削弱這個效應，未披露仍未決。", "evidence_ids": ["e0"]}}


def response(data, arm, past, counts=None, actions=None):
    packet = core.build_request(data, arm, past)
    stage = packet["stage"]
    rows = []
    for view in packet["context"]["cases"]:
        ident = view["case_id"]
        n = (counts or {}).get((arm, ident), 1)
        action_id = (actions or {}).get((arm, ident), "operations") if stage == 0 else None
        if view["stopped"]:
            action_id = None
        action = "ask" if action_id else "stop"
        question = {"action": action, "question": "查核此事件的公開營運狀態，結果將如何改變評估？" if action_id else None,
            "parent_question": view["question"], "rationale": "虛構測試的行動理由。", "evidence_ids": ["e0"],
            "check": {"source": "虛構資料頁", "metric": "產線啟動狀態", "period": "2025 年 1 月"} if action_id else None,
            "expectations": [{"explanation": "產線已啟動", "expected": "來源確認啟動", "update": "支持事件存在，成本影響未決"},
                             {"explanation": "產線未啟動", "expected": "來源明示尚未啟動", "update": "撤回當期已啟動前提"}] if action_id else []}
        known = {item["id"] for item in view["evidence"]}
        rows.append({"case_id": ident, "hypotheses": [candidate(i + 1) for i in range(n)] if stage == 0 else [],
            "hypothesis_updates": [{"hypothesis_id": c["id"], "status": "unresolved", "evidence_ids": ["e0"],
                                    "reason": "成本影響缺少資料，保持條件假說。"} for c in view["initial_hypotheses"]],
            "task_findings": [{"target_id": t["id"], "status": "supported" if "e1" in known else "unresolved",
                               "evidence_ids": ["e1"] if "e1" in known else ["e0"], "reason": "虛構測試判斷。"}
                              for t in view["task_targets"]],
            "gaps": ["仍缺少同口徑成本。"], "selected_action_id": action_id, "next_question": question})
    return {"request_sha256": packet["request_sha256"], "cases": rows}


def experiment(data=None, counts=None, actions=None):
    data = data or dataset()
    replays = {}
    for arm in core.ARMS:
        past = []
        for stage in range(3):
            raw = response(data, arm, past, counts, actions)
            core.accept_response(data, arm, past, raw)
            past.append(raw)
        replays[arm] = core.replay(data, arm, past)
    return data, replays


def judgment(ident_key, ident, evidence):
    return {ident_key: ident, "decision_correct": True, "source_scope_correct": True,
            "false_exclusion": False, "major_flags": [], "rationale": "虛構軟體測試評分，非真實模型評審。",
            "evidence_quotes": [{"evidence_id": evidence["id"], "quote": evidence["quote"]}]}


def review_bundles(data, replays, *, advantage=False):
    packets = review.make_review_packets(data, replays, "Synthetic software rubric; not an experiment.")
    bundles = {}
    for round_id, bundle in packets.items():
        rows = []
        for item in bundle["packet"]["items"]:
            arm = bundle["mapping"][item["item_id"]]["arm"]
            value = 2 if advantage and arm == "hypogen" else 1
            candidates = [{"hypothesis_id": c["id"], "quality": dict.fromkeys(review.QUALITY_AXES, value),
                "useful_testable": True, "mechanism_family": f"fictional mechanism {index}", "major_flags": [],
                "rationale": "虛構初始品質。", "evidence_quotes": [{"evidence_id": "e0", "quote": item["initial_evidence"][0]["quote"]}]}
                for index, c in enumerate(item["initial_hypotheses"])]
            stop = item["first_action"]["next_question"]["action"] == "stop"
            rows.append({"item_id": item["item_id"], "candidates": candidates,
                "nonredundant_useful_hypothesis_ids": [c["hypothesis_id"] for c in candidates],
                "zero_hypothesis_assessment": "not_applicable" if candidates else "justified", "goal_alignment": 2,
                "first_action": {"appropriate_action": True, "depth": None if stop else dict.fromkeys(review.DEPTH_AXES, value),
                                 "stop_assessment": "justified" if stop else "not_applicable", "major_flags": [], "rationale": "虛構行動評估。"},
                "stages": [{"stage": trace["stage"],
                    "task_findings": [judgment("target_id", row["target_id"], trace["visible_evidence"][-1]) for row in trace["task_findings"]],
                    "hypothesis_updates": [judgment("hypothesis_id", row["hypothesis_id"], trace["visible_evidence"][-1]) for row in trace["hypothesis_updates"]],
                    "major_flags": [], "rationale": "虛構逐階段評分。"} for trace in item["stages"]]})
        bundles[round_id] = {**bundle, "response": {"request_sha256": bundle["packet"]["request_sha256"],
                                                   "items": rows, "limitations": "Fabricated test ratings only."}}
    return bundles


def rating(bundles, arm, case_id="FIX-1", round_id="review-1"):
    bundle = bundles[round_id]
    ident = next(i for i, key in bundle["mapping"].items() if key == {"case_id": case_id, "arm": arm})
    return next(row for row in bundle["response"]["items"] if row["item_id"] == ident)


def summary(data, replays, bundles):
    return review.summarize_reviews(data, replays, bundles, delivery_complete=True)


def promising_fixture():
    data, replays = experiment(actions={("direct_astra", "FIX-1"): "address"})
    return data, replays, review_bundles(data, replays, advantage=True)


def test_packets_reverse_identical_items_and_hide_method_metadata():
    data, replays = experiment()
    packets = review.make_review_packets(data, replays, "Fixture rubric")
    one, two = packets["review-1"]["packet"], packets["review-2"]["packet"]
    strip = lambda item: {k: v for k, v in item.items() if k != "item_id"}
    assert [strip(i) for i in one["items"]] == [strip(i) for i in reversed(two["items"])]
    serialized = json.dumps(one, ensure_ascii=False)
    assert "gate_changed_cases" not in serialized and "candidate_gate_rejections" not in serialized
    assert "direct_astra" not in serialized and '"arm"' not in serialized
    for item in one["items"]:
        assert [t["stage"] for t in item["stages"]] == [0, 1, 2]
        assert {e["id"] for e in item["stages"][0]["visible_evidence"]} == {"e0"}
        assert {e["id"] for e in item["stages"][1]["visible_evidence"]} == {"e0", "e1"}
        assert item["stages"][0]["hypothesis_updates"] == []
        assert item["stages"][1]["hypothesis_updates"][0]["hypothesis_id"] == "h1"


def test_fixture_cannot_pass_live_gate_even_when_all_descriptive_checks_pass():
    data, replays, bundles = promising_fixture()
    result = summary(data, replays, bundles)
    assert result["pilot_gate"]["descriptive_checks_passed"] is True
    assert result["pilot_gate"]["passed"] is False
    assert result["pilot_gate"]["failed_checks"] == ["synthetic_fixture_not_live_evidence"]
    assert result["pilot_gate"]["formal_success"] is False
    assert all(c["mean_quality_difference"] == 6 and c["mean_depth_difference"] == 4 for c in result["comparisons"])
    assert all(c["common_task_correct_case_difference"] == 1 for c in result["comparisons"])


def test_tied_common_task_results_fail_even_with_large_q_d_gains():
    data, replays = experiment()
    result = summary(data, replays, review_bundles(data, replays, advantage=True))
    assert all(c["checks"]["quality_improvement_at_least_half_point"] for c in result["comparisons"])
    assert all(not c["checks"]["strict_common_task_completion_improvement"] for c in result["comparisons"])


def test_every_initial_candidate_enters_q_and_cannot_be_deleted_from_review():
    data, replays = experiment(counts={(a, "FIX-1"): 3 for a in core.ARMS})
    bundles = review_bundles(data, replays)
    for round_id in review.ROUND_IDS:
        h = rating(bundles, "hypogen", round_id=round_id)
        h["candidates"][0]["quality"] = dict.fromkeys(review.QUALITY_AXES, 2)
        for c in h["candidates"][1:]:
            c["quality"] = dict.fromkeys(review.QUALITY_AXES, 0)
            c["useful_testable"] = False
        h["nonredundant_useful_hypothesis_ids"] = ["h1"]
    result = summary(data, replays, bundles)
    hrow = next(r for r in result["case_scores"] if r["arm"] == "hypogen")
    assert hrow["initial_quality_totals"] == [12, 0, 0]
    assert hrow["initial_quality_mean"] == 4
    assert result["comparisons"][0]["regression_case_ids"]["useful_coverage"] == ["FIX-1"]
    rating(bundles, "hypogen")["candidates"].pop()
    with pytest.raises(ValueError, match="Initial candidate reviews"):
        summary(data, replays, bundles)


def test_required_zero_is_na_and_blocks_gate_without_automatic_semantic_failure():
    data, replays = experiment(counts={("hypogen", "FIX-1"): 0})
    result = summary(data, replays, review_bundles(data, replays))
    h = next(r for r in result["case_scores"] if r["arm"] == "hypogen")
    assert h["initial_quality_mean"] is None and h["zero_hypothesis_assessment"] == "justified"
    assert h["appropriate_first_action"] is True and h["reviewed_task_resolution"] is True
    assert result["comparisons"][0]["mean_quality_difference"] is None
    assert result["comparisons"][0]["required_quality_missing_case_ids"] == ["FIX-1"]
    assert result["comparisons"][0]["checks"]["required_quality_complete"] is False


def test_required_justified_stop_is_na_but_not_automatically_inappropriate():
    data, replays = experiment(actions={(a, "FIX-1"): None for a in core.ARMS})
    result = summary(data, replays, review_bundles(data, replays))
    assert all(r["depth_total"] is None and r["appropriate_first_action"] for r in result["case_scores"])
    assert result["comparisons"][0]["mean_depth_difference"] is None
    assert result["comparisons"][0]["checks"]["required_depth_complete"] is False
    assert result["comparisons"][0]["checks"]["no_regression_appropriate_action"] is True


def test_optional_zero_stop_never_enters_primary_by_output_availability():
    data = dataset(2)
    data["cases"][0]["review_eligibility"].update(quality_required=False, question_required=False)
    data, replays = experiment(data, counts={(a, "FIX-1"): 0 for a in core.ARMS},
                               actions={(a, "FIX-1"): None for a in core.ARMS})
    result = summary(data, replays, review_bundles(data, replays, advantage=True))
    assert result["fixed_denominators"]["quality_case_ids"] == ["FIX-2"]
    assert result["fixed_denominators"]["question_case_ids"] == ["FIX-2"]
    assert result["aggregates"][0]["assigned_cases"] == 2
    assert result["aggregates"][0]["primary_mean_quality"] == 6
    assert result["aggregates"][0]["first_action_counts"] == {"ask": 1, "wait": 0, "stop": 1}


def test_empty_prefrozen_primary_sets_never_pass():
    data = dataset()
    data["cases"][0]["review_eligibility"].update(quality_required=False, question_required=False)
    data, replays = experiment(data)
    result = summary(data, replays, review_bundles(data, replays))
    assert result["comparisons"][0]["mean_quality_difference"] is None
    assert result["comparisons"][0]["checks"]["fixed_quality_set_nonempty"] is False
    assert result["comparisons"][0]["checks"]["fixed_question_set_nonempty"] is False


def test_one_good_round_cannot_cancel_second_round_loss():
    data, replays, bundles = promising_fixture()
    h = rating(bundles, "hypogen", round_id="review-2")
    h["first_action"]["depth"] = dict.fromkeys(review.DEPTH_AXES, 0)
    result = summary(data, replays, bundles)
    assert result["comparisons"][0]["checks"]["depth_improvement_at_least_half_point"] is True
    assert result["comparisons"][1]["checks"]["depth_improvement_at_least_half_point"] is False
    assert result["pilot_gate"]["descriptive_checks_passed"] is False


def test_case_axis_regression_cannot_be_cancelled_by_another_case():
    data, replays = experiment(dataset(2))
    bundles = review_bundles(data, replays, advantage=True)
    for rid in review.ROUND_IDS:
        h = rating(bundles, "hypogen", "FIX-1", rid)
        h["candidates"][0]["quality"]["E"] = 0
        h["candidates"][0]["useful_testable"] = False
        h["nonredundant_useful_hypothesis_ids"] = []
    result = summary(data, replays, bundles)
    assert result["comparisons"][0]["quality_axis_mean_differences"]["E"] == 0
    assert result["comparisons"][0]["regression_case_ids"]["quality_axis_E"] == ["FIX-1"]


def test_task_coverage_regression_cannot_hide_inside_net_task_gain():
    actions = {(a, f"FIX-{i}"): ("operations" if (a == "direct_astra") == (i == 1) else "address")
               for a in core.ARMS for i in range(1, 4)}
    data, replays = experiment(dataset(3), actions=actions)
    result = summary(data, replays, review_bundles(data, replays, advantage=True))
    assert result["comparisons"][0]["common_task_correct_case_difference"] == 1
    assert result["comparisons"][0]["regression_case_ids"]["task_coverage"] == ["FIX-1"]


def test_all_trajectory_errors_reviewed_and_repeated_ids_count_once():
    data, replays = experiment()
    bundles = review_bundles(data, replays)
    for rid in review.ROUND_IDS:
        h = rating(bundles, "hypogen", round_id=rid)
        for stage in h["stages"][1:]:
            stage["hypothesis_updates"][0]["false_exclusion"] = True
            stage["hypothesis_updates"][0]["major_flags"] = ["missing_as_refutation"]
        h["stages"][0]["task_findings"][0]["source_scope_correct"] = False
    result = summary(data, replays, bundles)
    h = next(r for r in result["case_scores"] if r["arm"] == "hypogen")
    assert h["trajectory_hypothesis_false_exclusions"] == 1
    assert h["trajectory_hypothesis_update_errors"] == 1
    assert h["trajectory_task_errors"] == 1
    assert h["reviewed_task_resolution"] is True  # final common task remains distinct
    assert result["comparisons"][0]["checks"]["no_regression_trajectory_hypothesis_false_exclusions"] is False


def test_initial_candidate_error_does_not_change_common_task_estimand():
    data, replays = experiment()
    bundles = review_bundles(data, replays)
    h = rating(bundles, "hypogen")
    h["candidates"][0]["major_flags"] = ["circular_condition"]
    h["candidates"][0]["useful_testable"] = False
    h["nonredundant_useful_hypothesis_ids"] = []
    result = summary(data, replays, bundles)
    row = next(r for r in result["case_scores"] if r["arm"] == "hypogen" and r["round"] == "review-1")
    assert row["reviewed_task_resolution"] is True
    assert result["comparisons"][0]["added_flags_by_case"]["FIX-1"] == ["circular_condition"]


def test_final_task_flag_blocks_task_completion_even_when_booleans_claim_true():
    data, replays = experiment()
    bundles = review_bundles(data, replays)
    rating(bundles, "hypogen")["stages"][2]["task_findings"][0]["major_flags"] = ["scope_mismatch"]
    result = summary(data, replays, bundles)
    h = next(r for r in result["case_scores"] if r["arm"] == "hypogen")
    assert h["mechanical_task_resolution"] is True and h["reviewed_task_resolution"] is False


def test_positive_stage_judgment_cannot_quote_later_reference_evidence():
    data, replays = experiment()
    bundles = review_bundles(data, replays)
    h = rating(bundles, "hypogen")
    h["stages"][0]["task_findings"][0]["evidence_quotes"] = [{"evidence_id": "e1", "quote": data["cases"][0]["evidence"][1]["quote"]}]
    with pytest.raises(ValueError, match="permitted stage scope"):
        summary(data, replays, bundles)
    h["stages"][0]["task_findings"][0]["decision_correct"] = False
    assert summary(data, replays, bundles)["comparisons"][0]["regression_case_ids"]["trajectory_task_errors"] == ["FIX-1"]


def test_initial_quality_cannot_be_rescued_or_penalized_by_future_reference_quote():
    data, replays = experiment()
    bundles = review_bundles(data, replays)
    c = rating(bundles, "hypogen")["candidates"][0]
    c["quality"]["E"] = 0
    c["useful_testable"] = False
    rating(bundles, "hypogen")["nonredundant_useful_hypothesis_ids"] = []
    c["evidence_quotes"] = [{"evidence_id": "e1", "quote": data["cases"][0]["evidence"][1]["quote"]}]
    with pytest.raises(ValueError, match="permitted stage scope"):
        summary(data, replays, bundles)


@pytest.mark.parametrize("mutation", [
    lambda row: row.update(goal_alignment=True),
    lambda row: row["candidates"][0]["quality"].update(E=True),
    lambda row: row["first_action"].update(appropriate_action="true"),
    lambda row: row["stages"][0].update(stage=False),
    lambda row: row["stages"][0]["task_findings"][0].update(false_exclusion=1),
    lambda row: row["first_action"]["depth"].update(update=3),
])
def test_review_types_and_scales_are_strict(mutation):
    data, replays = experiment()
    bundles = review_bundles(data, replays)
    mutation(rating(bundles, "hypogen"))
    with pytest.raises(ValueError):
        summary(data, replays, bundles)


@pytest.mark.parametrize("mutation", [
    lambda row: row["stages"].pop(),
    lambda row: row["stages"].__setitem__(1, deepcopy(row["stages"][0])),
    lambda row: row["stages"][1]["hypothesis_updates"].clear(),
    lambda row: row["stages"][0]["hypothesis_updates"].append(deepcopy(row["stages"][1]["hypothesis_updates"][0])),
    lambda row: row["stages"][0]["task_findings"][0].update(target_id="unknown"),
    lambda row: row["candidates"].append(deepcopy(row["candidates"][0])),
    lambda row: row["candidates"][0]["evidence_quotes"][0].update(quote="not a supplied quotation"),
    lambda row: row["first_action"].update(depth=None),
    lambda row: row["first_action"].update(stop_assessment="justified"),
    lambda row: row.update(zero_hypothesis_assessment="justified"),
    lambda row: row["stages"][0].update(major_flags=["other", "other"]),
])
def test_complete_unique_coverage_quotes_and_na_contract(mutation):
    data, replays = experiment()
    bundles = review_bundles(data, replays)
    mutation(rating(bundles, "hypogen"))
    with pytest.raises(ValueError):
        summary(data, replays, bundles)


def test_nonredundant_subset_requires_useful_distinct_declared_mechanisms():
    data, replays = experiment(counts={(a, "FIX-1"): 2 for a in core.ARMS})
    bundles = review_bundles(data, replays)
    h = rating(bundles, "hypogen")
    h["candidates"][1]["mechanism_family"] = "  FICTIONAL    mechanism 0  "
    with pytest.raises(ValueError, match="mechanism family"):
        summary(data, replays, bundles)


def test_nonredundant_coverage_cannot_omit_a_declared_useful_family():
    data, replays = experiment(counts={(a, "FIX-1"): 2 for a in core.ARMS})
    bundles = review_bundles(data, replays)
    rating(bundles, "hypogen")["nonredundant_useful_hypothesis_ids"] = ["h1"]
    with pytest.raises(ValueError, match="every declared useful family"):
        summary(data, replays, bundles)


def test_duplicate_useful_family_has_one_complete_representative():
    data, replays = experiment(counts={(a, "FIX-1"): 2 for a in core.ARMS})
    bundles = review_bundles(data, replays)
    for rid in review.ROUND_IDS:
        for arm in core.ARMS:
            row = rating(bundles, arm, round_id=rid)
            row["candidates"][1]["mechanism_family"] = row["candidates"][0]["mechanism_family"]
            row["nonredundant_useful_hypothesis_ids"] = ["h2"]
    result = summary(data, replays, bundles)
    assert all(r["published_hypotheses"] == 2 and r["useful_nonredundant_hypotheses"] == 1
               for r in result["case_scores"])


def test_false_exclusion_components_cannot_cancel_with_equal_maximum():
    data, replays = experiment(actions={("direct_astra", "FIX-1"): "address"})
    past = [event["response"] for event in replays["direct_astra"]["events"]]
    past[2] = deepcopy(past[2])
    past[2]["cases"][0]["task_findings"][0]["status"] = "ruled_out"
    replays["direct_astra"] = core.replay(data, "direct_astra", past)
    bundles = review_bundles(data, replays)
    for rid in review.ROUND_IDS:
        rating(bundles, "hypogen", round_id=rid)["stages"][2]["task_findings"][0]["false_exclusion"] = True
    result = summary(data, replays, bundles)
    rows = {r["arm"]: r for r in result["case_scores"] if r["round"] == "review-1"}
    assert rows["direct_astra"]["mechanical_task_false_exclusions"] == 1
    assert rows["direct_astra"]["reviewed_final_task_false_exclusions"] == 0
    assert rows["hypogen"]["mechanical_task_false_exclusions"] == 0
    assert rows["hypogen"]["reviewed_final_task_false_exclusions"] == 1
    assert max(rows["direct_astra"][k] for k in ("mechanical_task_false_exclusions", "reviewed_final_task_false_exclusions")) == 1
    assert max(rows["hypogen"][k] for k in ("mechanical_task_false_exclusions", "reviewed_final_task_false_exclusions")) == 1
    assert result["comparisons"][0]["checks"]["no_regression_reviewed_final_task_false_exclusions"] is False


def test_useful_flag_cannot_override_bad_quality_or_major_error():
    data, replays = experiment()
    bundles = review_bundles(data, replays)
    rating(bundles, "hypogen")["candidates"][0]["quality"]["F"] = 0
    with pytest.raises(ValueError, match="useful hypothesis"):
        summary(data, replays, bundles)


def test_mapping_packet_replay_or_missing_round_tampering_is_rejected():
    data, replays = experiment()
    bundles = review_bundles(data, replays)
    altered = deepcopy(bundles)
    ids = list(altered["review-1"]["mapping"])
    altered["review-1"]["mapping"][ids[0]], altered["review-1"]["mapping"][ids[1]] = altered["review-1"]["mapping"][ids[1]], altered["review-1"]["mapping"][ids[0]]
    with pytest.raises(ValueError, match="reconstruction"):
        summary(data, replays, altered)
    altered = deepcopy(replays)
    altered["hypogen"]["events"][0]["accepted_cases"]["FIX-1"]["gaps"] = ["tampered"]
    with pytest.raises(ValueError, match="reconstructed accepted"):
        summary(data, altered, bundles)
    with pytest.raises(ValueError, match="Both prespecified"):
        summary(data, replays, {"review-1": bundles["review-1"]})
    altered = deepcopy(bundles)
    altered["review-2"]["packet"]["items"][0]["task_reference"]["t1"]["reason"] = "tampered reference"
    with pytest.raises(ValueError, match="reconstruction"):
        summary(data, replays, altered)
    altered = deepcopy(bundles)
    altered["review-1"]["response"]["request_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="response hash"):
        summary(data, replays, altered)


def test_missing_dispatch_blocks_gate_even_with_complete_reviews():
    data, replays, bundles = promising_fixture()
    result = review.summarize_reviews(data, replays, bundles, delivery_complete=False)
    assert "incomplete_dispatch_delivery" in result["pilot_gate"]["failed_checks"]
    assert result["pilot_gate"]["descriptive_checks_passed"] is False


def test_public_summary_does_not_copy_private_text_or_maps():
    data, replays, bundles = promising_fixture()
    result = summary(data, replays, bundles)
    text = json.dumps(result, ensure_ascii=False)
    for private in (data["cases"][0]["question"], data["cases"][0]["task_targets"][0]["claim"],
                    data["cases"][0]["evidence"][0]["quote"], "fictional mechanism 0", "虛構初始品質。", "request_sha256"):
        assert private not in text
    assert result["semantic_verified"] is False
