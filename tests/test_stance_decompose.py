import json
from datetime import date

from research import economic_eval as ev
from research import stance_decompose as sd
from research import stance_playbook as sp

CARD = {"mechanism": "ATM 動用後流通股數增加。", "condition": "公司下達發行通知。",
        "prediction": "2024 年第三季 10-Q 的流通股數高於第二季，\n期末現金增加超過 5,000 萬美元。",
        "invalidation": "出售股數為零。", "financial_effect": "融資現金流入增加。", "baseline": "第二季 10-Q。",
        "public_check": "SEC EDGAR。"}
EVENT = {"id": "N01", "cik": "42", "target": "Test Co", "date": "2024-07-19"}


def draft(**over):
    base = dict(metric="shares_outstanding", period_end="2024-09-30", duration="instant", baseline="prior_period",
                band="relative", direction="up", lower=None, upper=None, magnitude_from_card=False,
                stance_below="base", stance_within="base", stance_above="bear", carries_core=True,
                source_text="2024 年第三季 10-Q 的流通股數高於第二季")
    return base | over


def answer(*signposts, **over):
    return {"core_claim": "ATM 會動用", "abstain_category": None, "abstain_reason": None,
            "signposts": list(signposts)} | over


def setup(tmp_path, replies):
    path = tmp_path / ev.OUTPUT / "dev72" / "cards"
    path.mkdir(parents=True)
    (path / "N01-Opus-A1.json").write_text(json.dumps({"card": CARD}, ensure_ascii=False))
    prompts = []

    def transport(model, prompt, schema):
        prompts.append(prompt)
        return replies[len(prompts) - 1], {"seconds": 1.0, "cost_usd": 0.02, "usage": {}}

    return ev.Store(tmp_path / "out", transport=transport), prompts


def test_direction_becomes_fixed_probabilities_and_default_bounds():
    made = sd.signpost(sd.Draft.model_validate(draft()))
    assert (made.p_below, made.p_within, made.p_above) == (.2, .3, .5)
    assert (made.lower, made.upper) == (-.02, .02)
    flow = sd.signpost(sd.Draft.model_validate(draft(metric="revenue", duration="quarter", direction="not_up")))
    assert (flow.lower, flow.upper, flow.p_above) == (-.05, .05, .2)
    shares = sd.signpost(sd.Draft.model_validate(draft(metric="diluted_shares", duration="quarter")))
    assert (shares.lower, shares.upper) == (-.02, .02)
    stated = sd.signpost(sd.Draft.model_validate(draft(metric="cash", band="change", lower=5e7, upper=5e7,
                                                        magnitude_from_card=True)))
    assert (stated.band, stated.lower) == ("change", 5e7)


def test_checks_reject_paraphrased_quotes_bad_metrics_and_past_periods():
    as_of = date(2024, 7, 19)
    assert sd.check(answer(draft()), CARD, as_of)[1] == []
    across_lines = draft(source_text="流通股數高於第二季，期末現金增加超過 5,000 萬美元")
    assert sd.check(answer(across_lines), CARD, as_of)[1] == []
    assert "原文" in sd.check(answer(draft(source_text="流通股數會比第二季高")), CARD, as_of)[1][0]
    assert "unknown metrics" in sd.check(answer(draft(metric="ebitda")), CARD, as_of)[1][0]
    assert "事件日之後" in sd.check(answer(draft(period_end="2024-06-30")), CARD, as_of)[1][0]
    assert sd.check(answer(draft(band="level")), CARD, as_of)[1]
    assert sd.check(answer(), CARD, as_of)[1]
    assert sd.check(answer(draft(), abstain_category="other"), CARD, as_of)[1]


def test_calendar_lists_only_reports_public_at_the_cutoff():
    rows = [{"end": "2024-03-30", "val": 1, "filed": "2024-05-03", "accn": "Q2", "form": "10-Q", "fy": 2024, "fp": "Q2"},
            {"end": "2023-12-30", "val": 1, "filed": "2024-05-03", "accn": "Q2", "form": "10-Q", "fy": 2024, "fp": "Q2"},
            {"end": "2024-06-29", "val": 1, "filed": "2024-08-02", "accn": "Q3", "form": "10-Q", "fy": 2024, "fp": "Q3"},
            {"end": "2024-03-30", "val": 1, "filed": "2024-05-03", "accn": "8K", "form": "8-K", "fy": 2024, "fp": "Q2"}]
    facts = {"facts": {"us-gaap": {"Assets": {"units": {"USD": rows}}}}}
    assert sd.calendar(facts, date(2024, 7, 19)) == [
        {"form": "10-Q", "filed": "2024-05-03", "fiscal": "FY2024 Q2", "period_end": "2024-03-30"}]
    assert sd.calendar(None, date(2024, 7, 19)) == []


def test_a_failed_attempt_is_retried_once_with_its_errors_and_the_prompt_hides_the_arm(tmp_path):
    store, prompts = setup(tmp_path, [answer(draft(source_text="改寫過的句子")), answer(draft())])
    record = sd.decompose(store, tmp_path, "dev72/N01-Opus-A1", EVENT, tmp_path / "cache")
    assert (record["status"], record["attempts"], record["core_covered"]) == ("translated", 2, True)
    assert "上一次的輸出" in prompts[1] and "原文" in prompts[1]
    assert "Opus" not in prompts[0] and "A1" not in prompts[0].replace("N01", "")
    book = sp.Playbook.model_validate(sd.playbook(record))
    assert book.signposts[0].p_above == .5
    again = sd.decompose(store, tmp_path, "dev72/N01-Opus-A1", EVENT, tmp_path / "cache")
    assert again == record and len(prompts) == 2
    assert sd.spend(tmp_path / "out") == {"calls": 2, "cards": 1, "usd": .04, "usd_per_card": .04}


def test_abstentions_and_invalid_cards_are_recorded(tmp_path):
    reply = answer(abstain_category="non_financial_event", abstain_reason="董事異動")
    store, _ = setup(tmp_path, [reply])
    record = sd.decompose(store, tmp_path, "dev72/N01-Opus-A1", EVENT, tmp_path / "cache")
    assert record["status"] == "abstained"
    assert sd.playbook(record)["abstain_reason"] == "non_financial_event: 董事異動"
    store, _ = setup(tmp_path / "b", [answer(draft(metric="ebitda"))] * 2)
    record = sd.decompose(store, tmp_path / "b", "dev72/N01-Opus-A1", EVENT, tmp_path / "cache")
    assert record["status"] == "invalid" and record["attempts"] == 2 and sd.playbook(record) is None
    (tmp_path / "b" / ev.OUTPUT / "dev72" / "cards" / "N01-Opus-N.json").write_text('{"card": null}')
    empty = sd.decompose(store, tmp_path / "b", "dev72/N01-Opus-N", EVENT, tmp_path / "cache")
    assert (empty["status"], empty["attempts"]) == ("no_card", 0) and sd.playbook(empty) is None
    off_core = answer(draft(carries_core=False))
    store, _ = setup(tmp_path / "c", [off_core])
    assert sd.decompose(store, tmp_path / "c", "dev72/N01-Opus-A1", EVENT, tmp_path / "cache")["core_covered"] is False
