from threading import Event
from zipfile import ZipFile

from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e5 as pilot
from benchmarks import hypothesis_improvement_e5_model_review as simulated
from benchmarks import hypothesis_improvement_e5_report as report
from benchmarks import hypothesis_improvement_review as review


def test_e5_freeze_and_interruption_before_a_complete_pool(tmp_path):
    manifest = pilot.seal(tmp_path, pilot.CASES)
    assert manifest["planned_calls"] == {"generation": 72, "selection": 24, "total": 96}
    _, data = pilot.load(tmp_path)
    assert sum(case["positive"] for case in data["cases"].values()) == 16
    assert all(case["reference_for_review"] not in data["generation-requests"][ident]["prompt"]
               for ident, case in data["cases"].items())
    assert len({trial["attempt_id"] for trial in data["assignments"].values()}) == 72
    stop = Event()
    stop.set()
    status = pilot.run(tmp_path, manifest, data, stop)
    assert status["interrupted"]
    assert status["generation"]["statuses"] == {"queued": 72}
    assert status["selection"]["started"] == 0
    assert all(set(row["methods"]) == set(pilot.METHODS) and
               all(method["status"] == "incomplete_pool" for method in row["methods"].values())
               for row in e1.read(tmp_path / "selection.json")["cases"].values())


def test_e5_blind_packet_only_resolves_disagreement_after_third_ballot(tmp_path):
    inventory = {}
    context = {"target": "Alpha", "as_of": "2025-03-05", "horizon": "2025-12-31",
               "event_text": "研究交易條款", "evidence": []}
    task = review.add_case(inventory, "E5-00", context)
    review.add_card(task["gaps"], "交易尚待交割", {"trial_id": "E5-00-g1"})
    folder, mapping = report.export_ballots(tmp_path, inventory, {"E5-00": {"reference_for_review": "需交割證據"}})
    alias, row = next(iter(mapping.items()))
    code = next(iter(row["gaps"]))
    with ZipFile(tmp_path / "e5-reviewer-a.zip") as archive:
        assert "gap-a.csv" in archive.namelist() and "gap-b.csv" not in archive.namelist()
        assert b"E5-00-g1" not in archive.read("cards.json")
        assert "需交割證據" in archive.read("reference.md").decode()
    with ZipFile(tmp_path / "e5-reviewer-b.zip") as archive:
        assert "gap-b.csv" in archive.namelist() and "gap-a.csv" not in archive.namelist()
    (tmp_path / "review-key.restricted.json").unlink()
    _, rebound = report.export_ballots(tmp_path, inventory, {"E5-00": {"reference_for_review": "需交割證據"}})
    assert rebound == mapping
    for side, answer in (("a", "1"), ("b", "0")):
        review.write_csv(folder / f"gap-{side}.csv", review.GAP_SHEET, [
            {"case": alias, "code": code, "reviewer_id": side, "gap_correct": answer, "reason": "同案來源"},
        ])
    _, gaps, stats = report.accepted_ballots(tmp_path, folder, mapping)
    assert gaps == {} and len(stats["gaps"]["unresolved_disagreements"]) == 1
    review.write_csv(folder / "gap-c.csv", review.GAP_SHEET, [
        {"case": alias, "code": code, "reviewer_id": "c", "gap_correct": "1", "reason": "原文有交割條件"},
    ])
    _, gaps, stats = report.accepted_ballots(tmp_path, folder, mapping)
    assert gaps == {"E5-00-g1": True} and stats["gaps"]["adjudicated"] == 1
    assert not stats["gaps"]["unresolved_disagreements"]


def test_e5_simulated_review_keeps_reasons_and_rejects_out_of_scope_citations():
    cards = {"R-1": {"task": {"evidence": [{"id": "visible"}]}, "candidates": {}, "gaps": {"G-1": "待交割"}}}
    requests = simulated.requests_for(cards, {"R-1": "需交割證據"})
    assert list(requests) == ["batch-01"]
    assert "需交割證據" in requests["batch-01"]["request"]["prompt"]
    note = {"case": "R-1", "code": "G-1", "evidence_ids": ["outside"], "reason": "來源顯示條件式交割。",
            "gap_correct": True}
    states = {("E5-batch-01", "review"): {"status": "completed", "response": {"gaps": [note], "candidates": []}}}
    rows, issues = simulated.merge_ballots(cards, requests, states)
    assert rows["gaps"][0]["reason"] == note["reason"]
    assert rows["gaps"][0]["gap_correct"] is None
    assert issues[0]["unknown_evidence"] == ["outside"]
