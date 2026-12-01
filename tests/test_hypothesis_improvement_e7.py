from pathlib import Path
from zipfile import ZipFile

from frozen_hypothesis_replay import replay_archive_if_needed

from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e7 as e7


def test_resolve_citations_rejects_future_sources_and_keeps_assumptions_separate():
    now = "2025-01-03T00:00:00+00:00"
    row = {"id": "first", "document_id": "doc", "kind": "disclosure", "synthetic": False,
           "published_at": now, "obtained_at": now}
    visible, claims = e7.citation_scope({
        "as_of": now,
        "evidence": [row, row | {"id": "later", "obtained_at": "2025-01-04T00:00:00+00:00"},
                     row | {"id": "synthetic", "synthetic": True}],
        "claims": [{"id": "fact", "kind": "fact", "evidence_id": "first"},
                   {"id": "prediction", "kind": "assumption"},
                   {"id": "future_fact", "kind": "fact", "evidence_id": "later"}],
    })
    assert visible == {"first": "doc"}
    assert e7.resolve_citations(["fact", "first", "prediction", "future_fact", "synthetic"], visible, claims) == (
        ["first"], ["future_fact", "synthetic"],
    )
    assert e7.resolve_citations(["prediction"], visible, claims) == ([], [])


def test_overlap_and_withdrawal_resolve_different_questions():
    rows = [
        {"id": label, "citations": ["a", "b"], "condition": "共同前提"}
        for label in ("h1", "h2", "h3")
    ] + [{"id": "h4", "citations": ["c"], "condition": "獨立條件"}]
    assert e7.select_overlap(rows) == ["h1", "h2", "h4"]
    loss = e7.withdrawal_losses(rows[:2] + rows[3:], {"a": "doc-1", "b": "doc-1", "c": "doc-2"})
    assert loss == {
        "paragraphs": {"a": 2, "b": 2, "c": 1}, "documents": {"doc-1": 2, "doc-2": 1},
        "worst_paragraph": 2, "worst_document": 2,
    }


def test_e7_replays_and_scores_only_after_selection_is_saved(tmp_path, monkeypatch, request):
    if replay_archive_if_needed(tmp_path, request.node.nodeid):
        return
    docs = Path(e7.e5.DOCS)
    e5_root, e6_root = tmp_path / "e5", tmp_path / "e6"
    for archive, root in (("e5-confirmation/e5-replay.zip", e5_root), ("e6-comparison/e6-replay.zip", e6_root)):
        with ZipFile(docs / archive) as source:
            source.extractall(root)
    out = tmp_path / "selection"
    out.mkdir()
    read_reviews = e7.read_reviews

    def after_selection(*args):
        sealed = e1.read(out / "selection.json")
        assert sealed["model_calls_started"] == 0
        assert len(sealed["cases"]) == 24
        assert all(len(method["selected_ids"]) <= 3 for case in sealed["cases"].values()
                   for method in case["methods"].values())
        return read_reviews(*args)

    monkeypatch.setattr(e7, "read_reviews", after_selection)
    e7.replay(out, e5_root, e6_root)
    results = e1.read(out / "e7-results.json")
    methods = results["summary"]["methods"]
    assert results["graded_cards"] == 240
    assert methods["linkage_only"]["principal_hits"] == 1
    assert methods["expanded_order"]["principal_hits"] == methods["expanded_overlap"]["principal_hits"] == 14
    assert methods["expanded_overlap"]["selected"] < methods["expanded_order"]["selected"]
    assert methods["astra_order"]["principal_hits"] == 16
