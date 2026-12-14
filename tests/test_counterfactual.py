"""Deterministic integration checks. No model, browser or SEC access."""
from datetime import timedelta
from decimal import Decimal
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from research import counterfactual as cf
from research import counterfactual_benchmark as bench
from research import counterfactual_run as run
from research import economic_eval as ev

EXAMPLES = Path("docs/experiments/counterfactual-evidence/examples")


def pair():
    case, field, pivot, step = bench.sample("disposal", 0)
    return case, bench.observation(case, field, pivot + step)


def change(case, **kwargs):
    return cf.Case.model_validate(case.model_dump() | kwargs)


@pytest.mark.parametrize("kind,symbol,threshold", [
    ("disposal", "p", "10"), ("refinancing", "r", "0.04"), ("supply", "P", "13"),
])
def test_threshold_and_endpoint_sensitivity(kind, symbol, threshold):
    case, *_ = bench.sample(kind, 0)
    p = cf.plan(case)
    s = p["sensitivity"][symbol]
    assert Decimal(s["threshold_at_midpoints"]) == Decimal(threshold)
    assert s["flips"] and Decimal(s["at_low"]) == -Decimal(s["at_high"])
    assert p["selected"] == f"check-{symbol}"
    assert p["before"]["direction"] == "unknown"


def test_zero_slope_and_boundary():
    case, _ = pair()
    inputs = case.inputs | {"Q": cf.Input(low=0, high=0)}
    p = cf.plan(change(case, inputs=inputs))
    assert p["sensitivity"]["p"]["threshold_at_midpoints"] is None
    assert p["sensitivity"]["p"]["sensitivity"] == "0"
    assert p["before"]["assumed"] == ["Q"]
    assert cf.sign(0, 0) == "flat"
    assert cf.sign(-10, 0) == cf.sign(0, 10) == "unknown"


def test_information_utility_and_no_budget():
    case, r = pair()
    q = case.queries[0]
    perfect = q.model_copy(update={"high_if_positive": 1., "high_if_negative": 0.})
    assert cf.information(.5, perfect) == pytest.approx(1)
    assert cf.information(.5, q) == pytest.approx(.2780719051)
    same = q.model_copy(update={"high_if_positive": .8})
    assert cf.plan(change(case, queries=[same]))["selected"] is None
    assert cf.plan(change(case, queries=[q.model_copy(update={"availability": 0.})]))["selected"] is None
    no = change(case, budget=0)
    sealed = cf.plan(no)
    assert cf.update(no, sealed, None)["spent"] == 0
    with pytest.raises(ValueError, match="no query"):
        cf.update(no, sealed, r)
    cheap = q.model_copy(update={"id": "cheaper", "cost": .25, "availability": .5})
    assert cf.plan(change(case, queries=[q, cheap]))["selected"] == "cheaper"


def test_bayes_and_arithmetic_are_separate():
    case, r = pair()
    p = cf.plan(case)
    result = cf.update(case, p, r)
    assert result["p_positive"] == pytest.approx(.2)
    assert result["after"] == {"direction": "negative", "low": "-110", "high": "-90",
                               "assumed": [], "missing": []}
    # Uncertain cost range prevents a sign conclusion even after a high price observation.
    r = bench.observation(case, "p", Decimal("10.05"))
    result = cf.update(case, p, r)
    assert result["after"]["direction"] == "unknown"
    assert result["p_positive"] == pytest.approx(.2)
    assert set(cf.card(case, p, result)) == set(ev.FIELDS)


@pytest.mark.parametrize("field,value,status", [
    ("quality", "proxy", "proxy"), ("quality", "missing", "missing"),
    ("unit", "EUR/lot", "incomparable"), ("period", "FY2025", "incomparable"),
    ("issuer", "different company", "incomparable"), ("field", "Q", "incomparable"),
])
def test_uninformative_readings_preserve_prior_and_bounds(field, value, status):
    case, r = pair()
    p = cf.plan(case)
    result = cf.update(case, p, r.model_copy(update={field: value}))
    assert (result["status"], result["p_positive"], result["after"]) == (status, .5, p["before"])


def test_future_and_repeated_evidence_is_never_accepted():
    case, r = pair()
    p = cf.plan(case)
    for update, status in [
        ({"obtained_at": case.event.as_of + timedelta(seconds=1)}, "after_cutoff"),
        ({"source": case.event.documents[0].source}, "ineligible_source"),
        ({"kind": "scenario"}, "ineligible_source"),
    ]:
        d = r.document.model_copy(update=update)
        result = cf.update(case, p, r.model_copy(update={"document": d}))
        assert result["status"] == status and result["reference"] is None
        assert result["after"] == p["before"]


def test_bound_conflict_missing_and_split_straddling():
    case, r = pair()
    p = cf.plan(case)
    assert cf.update(case, p, None)["status"] == "missing"
    outside = bench.observation(case, "p", Decimal(14))
    assert cf.update(case, p, outside)["status"] == "source_conflict"
    raw = r.model_dump()
    raw["document"]["paragraphs"]["1"] = "FY2026 p = 9 to 11 USD/lot"
    raw["bounds"] = {"low": 9, "high": 11}
    result = cf.update(case, p, cf.Reading.model_validate(raw))
    assert result["status"] == "straddles_split" and result["p_positive"] == .5
    assert result["after"]["direction"] == "unknown"


def test_bad_inputs_rejected():
    case, r = pair()
    with pytest.raises(ValidationError, match="reversed"):
        cf.Bounds(low=20, high=1)
    with pytest.raises(ValidationError, match="numeric bounds"):
        cf.Reading.model_validate(r.model_dump() | {"bounds": {"low": 999, "high": 999}})
    with pytest.raises(ValidationError, match="duplicate"):
        change(case, queries=case.queries * 2)
    with pytest.raises(ValidationError, match="synthetic"):
        change(case, synthetic=False)
    with pytest.raises(ValidationError, match="source"):
        change(case, inputs=case.inputs | {"p": cf.Input(low=8, high=12, reference="fake:1")})
    with pytest.raises(ValueError, match="unselected"):
        cf.update(case, cf.plan(case), r.model_copy(update={"query_id": "elsewhere"}))
    with pytest.raises(ValueError, match="changed"):
        cf.update(case, cf.plan(case) | {"selected": "elsewhere"}, r)


def test_resolution_reads_only_one_file_and_is_write_once(tmp_path):
    case, r = pair()
    out = tmp_path / "run"
    plan = run.prepare(case, out)
    assert plan["selected"] == "check-p"
    (tmp_path / "check-T.json").write_text("not JSON")
    (tmp_path / "check-p.json").write_text(r.model_dump_json())
    resolved = run.settle(out, tmp_path)
    assert resolved["result"]["status"] == "updated"
    assert run.settle(out, tmp_path) == resolved
    (tmp_path / "check-p.json").unlink()
    with pytest.raises(ValueError, match="differs"):
        run.settle(out, tmp_path)
    (out / "plan.json").write_text(json.dumps(plan | {"selected": "../other"}))
    with pytest.raises(ValueError, match="mismatch"):
        run.settle(out, tmp_path)


def test_n24_unreported_contract_terms_stay_unknown(tmp_path):
    case = cf.Case.model_validate_json((EXAMPLES / "N24.json").read_text())
    plan = run.prepare(case, tmp_path)
    assert plan["selected"] is None and not plan["sensitivity"]
    record = run.settle(tmp_path, tmp_path)
    assert record["result"]["status"] == "missing_inputs"
    assert record["result"]["after"]["direction"] == "unknown"
    assert "外購到廠單價" in record["card"]["financial_effect"]
    assert "None" not in json.dumps(record)


def test_unpack_keeps_end_of_item_and_exhibits():
    case, _ = pair()
    def part(form, name, text):
        return f"<DOCUMENT>\n<TYPE>{form}\n<FILENAME>{name}\n<TEXT>{text}</TEXT></DOCUMENT>"
    data = (part("8-K", "main.htm", "X" * 2600 + " impairment") + part("EX-99.1", "a.htm", "supply") +
            part("GRAPHIC", "logo.jpg", "skip")).encode()
    meta = run.Submission(id="abc", source="submission", obtained_at=bench.DAY, published_at=bench.DAY)
    first, exhibit = run.unpack(data, meta, case.event)
    assert first.paragraphs["1"].endswith("impairment")
    assert exhibit.paragraphs["1"] == "supply" and exhibit.kind == "disclosure"
    late = meta.model_copy(update={"obtained_at": case.event.as_of + timedelta(seconds=1)})
    assert run.unpack(data, late, case.event) == []


def test_two_calls_keep_the_reading_out_of_the_first_prompt(tmp_path):
    case, r = pair()
    calls = []
    draft = {field: "現有資料不足以確認" for field in ev.FIELDS}
    def fixture(model, prompt, schema):
        calls.append(prompt)
        if len(calls) == 1:
            result = draft | {"rival": "採購節省", "distinguishing_observation": "核對外購價格",
                              "known_fact_ids": ["start:1"]}
        else:
            result = draft | {"issues": [{"code": "no_rival", "note": "缺對照"}], "condition": "外購增加成本"}
        return result, {"seconds": .01}
    (tmp_path / "check-p.json").write_text(r.model_dump_json())
    out = tmp_path / "model"
    store = ev.Store(out, transport=fixture, max_calls=2)
    record = run.generate(case, out, tmp_path, "Terra", store)
    assert record["card"]["condition"] == "外購增加成本"
    assert record["calculation"]["after"]["direction"] == "negative"
    assert run.generate(case, out, tmp_path, "Terra", store) == record
    assert len(calls) == 2 and "fixture:read-p" not in calls[0] and "fixture:read-p" in calls[1]


def test_benchmark_has_negative_controls_and_counts_abstention():
    tasks = bench.blind()
    assert len({t["id"] for t in tasks}) == 96
    assert all("variant" not in t and "truth" not in t for t in tasks)
    summary, _ = bench.score()
    assert summary["all_correct"] == summary["events"] == 24
    assert bench.score({})[0]["unanswered"] == 96
    assert bench.score({t["id"]: "unknown" for t in tasks})[0]["all_correct"] == 0
    with pytest.raises(ValueError, match="unexpected"):
        bench.score({"fake": "positive"})


def test_fixed_document_comparison_never_scores_incomplete_and_resumes(tmp_path):
    from research import counterfactual_compare as comparison
    prompts = []
    def fixture(model, prompt, schema):
        prompts.append(prompt)
        assert "truth" not in prompt and "variant" not in prompt
        answer = {k: "" for k in ev.FIELDS} | {"direction": "unknown"}
        if "issues" in schema["properties"]:
            answer["issues"] = []
        return answer, {"seconds": .01, "usage": {}, "cost_usd": .01}
    limited = comparison.compare(ev.Store(tmp_path, transport=fixture, max_calls=4), "Terra")
    assert limited["status"] == "incomplete" and not (tmp_path / "report.json").exists()
    report = comparison.compare(ev.Store(tmp_path, transport=fixture, max_calls=380), "Terra")
    assert report["status"] == "complete" and len(prompts) == 384
    assert all(s["all_correct"] == 0 for s in report["scores"].values())
    assert report["cf_vs"]["Ng"]["event_ci95"] == [0, 0]
    assert comparison.compare(ev.Store(tmp_path, transport=fixture, max_calls=0), "Terra") == report
    with pytest.raises(ValueError, match="differs"):
        comparison.compare(ev.Store(tmp_path, transport=fixture, max_calls=0), "Astra")


def test_discover_preserves_only_verified_pre_cutoff_quotes(tmp_path):
    c = cf.Case.model_validate_json((EXAMPLES / "N24.json").read_text())
    late = c.event.documents[0].model_copy(update={"id": "new", "paragraphs": {"1": "future item"},
                                                   "obtained_at": c.event.as_of + timedelta(seconds=1)})
    event = c.event.model_copy(update={"documents": c.event.documents + [late]})
    proposal = dict(kind="disposal", driver="p", period="after closing", quantity_unit="tonne", currency="USD",
                    evidence=[{"reference": "release:1", "quote": "建立長期紙板供應安排"}],
                    mechanism="減少固定成本", rival="外購成本較高", public_check="找定價條款", gap="價格不明",
                    baseline=c.baseline)
    def fixture(model, prompt, schema):
        assert "future item" not in prompt
        return proposal, {"seconds": .01}
    record = run.discover(event, tmp_path, "Terra", ev.Store(tmp_path, transport=fixture))
    assert record["status"] == "symbolic" and record["plan"]["before"]["direction"] == "unknown"
    assert "future item" not in (tmp_path / "case.json").read_text()
    proposal["evidence"][0]["quote"] = "不存在的引文"
    with pytest.raises(ValueError, match="quote"):
        run.discover(event, tmp_path / "bad", "Terra", ev.Store(tmp_path / "bad", transport=fixture))


def test_empty_event_needs_no_call(tmp_path):
    c, _ = pair()
    event = c.event.model_copy(update={"documents": []})
    assert run.discover(event, tmp_path, "Terra", ev.Store(tmp_path, max_calls=0))["status"] == "abstain"
