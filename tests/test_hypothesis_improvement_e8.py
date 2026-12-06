from hashlib import sha256
from zipfile import ZipFile

import pytest

from benchmarks import hypothesis_improvement_e8 as e8
from benchmarks import hypothesis_improvement_e8_replay as replay
from benchmarks import hypothesis_improvement_e8_report as report


def test_seal_matches_context_and_alternates_first_call(tmp_path):
    manifest = e8.seal(tmp_path, e8.CASES)
    _, cases, requests = e8.load(tmp_path)

    assert len(cases) == 24
    assert sum(case["positive"] for case in cases.values()) == 16
    assert manifest["planned_calls"] == 48
    assert [(ident, arm) for ident, arm, *_ in list(e8.jobs(requests))[:4]] == [
        ("E8-01", "hypogen"), ("E8-01", "astra"), ("E8-02", "astra"), ("E8-02", "hypogen"),
    ]
    for ident, arms in requests.items():
        context = [request["prompt"].rsplit("\n\n", 1)[-1] for request in arms.values()]
        assert context[0] == context[1]
        assert all(cases[ident]["reference_for_review"] not in body["prompt"] for body in arms.values())


def test_renders_blind_review_and_preserves_all_vote_reasons(tmp_path):
    manifest = e8.seal(tmp_path, e8.CASES)
    _, _, requests = e8.load(tmp_path)
    assert report.prepare(tmp_path)["generation_pending"] == 48

    # These receipts exercise failure denominators and adjudication without model calls.
    path = tmp_path / "generation" / "calls"
    path.mkdir(parents=True)
    for ident, arm, request, _ in e8.jobs(requests):
        row = {"case": ident, "call": arm, "request_sha256": request["request_sha256"], "status": "error"}
        if ident == "E8-02" and arm == "astra":
            row.update(status="completed", response={
                "hypotheses": [],
                "assessment": {"evidence_limits": [], "public_checks": [], "supply_chain": [],
                               "trade_opportunities": [], "thesis": "併入項目尚待確認。",
                               "key_gap": "缺利潤率橋接。", "next_check": "查下一份季報。"},
                "business_linkages": [],
                "business_linkage_gap": "需當季 Wiz 業績與整合成本歸屬。",
            })
        e8.journal.atomic(path / f"{ident}-{arm}.json", row)
    state = report.prepare(tmp_path)
    assert state["cards"] == 1
    assert state["review_status"] == "awaiting_human_ballots"
    assert not (tmp_path / "e8-results.json").exists()
    with ZipFile(tmp_path / "e8-reviewer-a.zip") as packet:
        assert sorted(packet.namelist()) == ["README.md", "ballot-a.csv", "cards.json", "cards.md"]
        assert b"review_salt" not in packet.read("cards.json")

    folder = tmp_path / "blind-review"
    cards = e8.e1.read(folder / "cards.json")
    alias, code = next(iter(report.vocabulary(cards)))
    for sheet, correct in (("a", 1), ("b", 0), ("c", 1)):
        if sheet == "c":
            assert report.prepare(tmp_path, folder)["review_status"] == "awaiting_independent_adjudication"
        checks = dict.fromkeys(report.CHECKS, 0) | {"gap_correct": correct}
        report.write_csv(folder / f"ballot-{sheet}.csv", report.SHEET, [
            {"case": alias, "code": code, "reviewer_id": sheet, "reason": f"{sheet} 的理由", **checks},
        ])

    assert report.prepare(tmp_path, folder)["review_status"] == "complete"
    result = e8.e1.read(tmp_path / "e8-results.json")
    assert result["manifest_sha256"] == e8.digest(manifest)
    assert result["all_assigned"]["positive_cases"] == 16
    assert result["all_assigned"]["negative_cases"] == 8
    assert result["all_assigned"]["methods"]["astra_order"]["negative_successes"] == 1
    assert result["paired_generation"]["negative_cases"] == 0
    assert [vote["reason"] for vote in result["ballots"][0]["votes"]] == ["a 的理由", "b 的理由", "c 的理由"]



def test_e8_replay_uses_only_a_hash_matched_archive():
    source = "research_app/research.py"
    current = e8.implementation()
    assert replay.archived_sources({"code_sha256": current}) == {}

    with ZipFile(replay.V12_SOURCE) as archive:
        historical = archive.read(source)
    historical_sha = sha256(historical).hexdigest()
    pinned = current | {source: historical_sha}
    expected = {source: historical} if historical_sha != current[source] else {}
    assert replay.archived_sources({"code_sha256": pinned}) == expected

    with pytest.raises(ValueError, match="雜湊不符"):
        replay.archived_sources({"code_sha256": pinned | {source: "0" * 64}})
