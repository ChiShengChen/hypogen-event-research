"""A research plan is not proof of public access to the requested metric."""
from pathlib import Path
from research_app.question_audit import public_lookup_review
from research_app.auto_questions import AutoBatch, compile_batch, lines
from research.adaptive_generation.v18.design import load
from research.adaptive_generation.v18.examples import request


def test_flag_private_risk_as_uncertain_not_a_factual_assertion():
    review = public_lookup_review({
        "question": "個別客戶的原定採購計畫是否改變？",
        "source": "查公司年度報告及客戶公告，若已披露則比對。",
    })
    assert review["status"] == "unverified"
    assert "客戶及個案明細" in review["risks"]
    assert "尚未核實" in review["notice"]
    assert "不公開" not in review["notice"]


def test_report_source_and_direct_metric_do_not_automatically_prove_access():
    review = public_lookup_review({"question": "營收是否成長？", "metric": "季度總營收",
                                   "source": "公司 10-Q 財務報表"})
    assert review["status"] == "unverified"
    assert review["risks"] == []


def test_normal_compile_surfaces_review_without_rejecting_hypothesis():
    batch = AutoBatch.model_validate(load("costco"))
    batch.candidates = batch.candidates[:1]
    batch.candidates[0].source = "查公司季度公告中單一客戶收入；資料未揭露時保持未知。"
    batch.candidates[0].action = "ask"
    result = compile_batch(batch, request("costco")["data"], 1)
    assert len(result["selected"]) == 1
    assert result["selected"][0]["public_lookup"]["status"] == "unverified"
    assert result["selected"][0]["public_lookup"]["risks"]
    text = "\n".join(lines(result))
    assert "擬立即查核" in text and "尚未核實" in text
    assert "現在可查" not in text


def test_web_ui_does_not_present_model_guess_as_verified():
    ui = (Path(__file__).resolve().parents[1] / "research_app/web/app.js").read_text()
    assert 'row.action === "ask" ? "擬立即查核"' in ui
    assert 'metric("擬立即查核"' in ui
    assert 'row.public_lookup.notice' in ui
