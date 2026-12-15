"""Verify that the frozen development evidence still reproduces offline."""

import json

from research.adaptive_generation.v18.design import ARMS, CASES, HERE, mapping, task
from research.adaptive_generation.v18.examples import replay
from research.adaptive_generation.v18.score import score
from research.adaptive_generation.v18.showcase import PAGE, render


def test_archive_and_panel_rotation():
    assert score() == json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    for case in CASES:
        for position in "ABCDE":
            assert {mapping(case, i)[position] for i in range(5)} == set(ARMS)


def test_legacy_question_prompt_control():
    assert task("v12") == task("v16") == task("v17")


def test_conditional_text_examples():
    for name, expected in (("costco", 4), ("asml", 3)):
        report = replay(name)
        auto = report["auto_questions"]
        assert not auto["verified_sources"] and not auto["reviewed_count"]
        assert len(auto["selected"]) == len(report["perspective_questions"]) == expected
        assert auto["candidate_count"] == expected + 1
        assert all(not row["evidence_ids"] for row in auto["selected"])
        assert len(auto["rejected"]) == 1
        section = report["markdown"].split("## 供應鏈公司分析")[0].rstrip() + "\n"
        assert section == (HERE / f"{name}.md").read_text(encoding="utf-8")
    assert PAGE.read_text(encoding="utf-8") == render()
