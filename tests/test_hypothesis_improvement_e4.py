from pathlib import Path
from zipfile import ZipFile

import pytest

from frozen_hypothesis_replay import replay_archive_if_needed

from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e4 as e4
from benchmarks.hypothesis_improvement_selection import build_pool
from benchmarks.v9_equal import digest


def evidence(*ids):
    return [{"id": ident, "kind": "disclosure", "synthetic": False} for ident in ids]


def candidate(ident, origin, endpoint):
    content = {"origin_business": "起點", "affected_company": "甲", "affected_business": "終點", "metric": ident,
               "origin_evidence_ids": origin, "affected_evidence_ids": endpoint, "condition": f"前提{ident}"}
    return {"candidate_id": ident, "ordinal": 1, "content": content, "content_sha256": digest(content),
            "rejection_reasons": []}


def test_e4_citations_generate_the_expected_signed_response_and_spectral_radius():
    rows = [candidate("one", ["a"], ["b"]), candidate("two", ["a", "b"], ["b", "c"])]
    features = e4.features(rows, evidence("c", "b", "a"))
    assert features["response"] == [[-1, -0.5], [-1, -0.5], [0, -0.5]]
    assert features["gram"][0] == pytest.approx([2 / 3, 1 / 3])
    assert features["gram"][1] == pytest.approx([1 / 3, 1 / 4])
    assert features["correlation"][0][1] == pytest.approx((2 / 3) ** 0.5)
    assert features["overlap"][0][1] == pytest.approx(2 / 3)
    assert e4.psd_radius([[1, -1], [-1, 1]]) == pytest.approx(2)
    assert e4.psd_radius([[1, 0, 0], [0, 1, 0], [0, 0, 1]]) == pytest.approx(1)
    assert e4.psd_radius([[1, 1, 1], [1, 1, 1], [1, 1, 1]]) == pytest.approx(3)
    assert e4.psd_radius([[1, 0.6, 0], [0.6, 1, 0], [0, 0, 0.1]]) == pytest.approx(1.6)


def test_e4_selection_uses_formula_and_retains_a_disjoint_candidate():
    rows = [candidate(name, ["a"], ["b"]) for name in ("one", "two", "three")]
    fourth = candidate("four", ["c"], ["d"])
    fourth["ordinal"] = 2
    trials = [{"trial_id": str(i), "admitted_candidates": [row]} for i, row in enumerate(rows)]
    trials[-1]["admitted_candidates"].append(fourth)
    pool = build_pool("test", trials)
    result = e4.rank_pool(pool, evidence("a", "b", "c", "d"))["methods"]
    assert result["s0"]["selected_ids"] == ["one", "two", "three"]
    for method in ("overlap", "gram", "spectral"):
        assert result[method]["selected_ids"] == ["one", "two", "four"]
    assert result["spectral"]["response_radius"] == pytest.approx(2)


def test_e4_replays_published_e1_and_binds_only_the_original_ratings(tmp_path, request):
    if replay_archive_if_needed(tmp_path, request.node.nodeid):
        return
    source, out = tmp_path / "e1", tmp_path / "e4"
    pilot = Path(e4.PILOT)
    with ZipFile(pilot / "e1-replay.zip") as archive:
        archive.extractall(source)
    manifest, data = e1.load(source)
    e1.build_pools(source, manifest, data)
    out.mkdir()
    rates = e4.replay(source, out, pilot / "e1-blind-review.zip", pilot / "e1-model-adjudication.zip")
    result = e1.read(out / "e4-results.json")
    assert result["model_calls_started"] == 0
    assert result["review"]["candidate_labels"] == 25
    assert rates["s0"]["positive_hit"] == {"yes": 2, "pending": 0, "total": 8}
    assert rates["overlap"]["positive_hit"]["yes"] == 3
    assert rates["gram"]["different_from_overlap"] == ["E1-04"]
    assert rates["spectral"]["different_from_overlap"] == ["E1-04"]
