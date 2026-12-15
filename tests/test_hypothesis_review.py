"""Verify the published review against archived cards and an independent EPS calculation."""

from decimal import Decimal as D
import json

from research.industry.forecast.review.replay import HERE, PICKS, run


def published():
    return json.loads((HERE / "results.json").read_bytes())


def test_archive_reproduces_review_and_original_text():
    result = run()
    assert result == published()
    cards = result["cards"]
    assert len(cards) == 6 and len({row["case"] for row in cards}) == 5
    assert tuple((row["case"], row["card"]["id"]) for row in cards) == PICKS
    sections = (HERE / "README.md").read_text(encoding="utf-8").split("\n## ")[1:7]
    for item, section in zip(cards, sections, strict=True):
        card = item["card"]
        assert card["origin"] == "pending" and card["status"] == "needs_inputs"
        assert f"{item['case']} · {card['id']}" in section
        for key in ("question", "mechanism", "rival", "period", "public_check", "falsifier"):
            assert card[key] and card[key] in section


def test_supplier_thresholds_are_tight_at_units_and_cents():
    example = published()["supplier_S2_F1"]
    assert example["illustrative_only"] is True
    target = D(example["assumed_eps_target"])
    assert target == D("0.65")
    model = example["case"]["model"]
    before = model["before"]
    after = {k: D(v) for k, v in model["after"].items()}
    rest = D(model["revenue"]) * D(model["gross_margin"]) - D(before["recognized"]) * (
        D(before["net_price"]) - D(before["unit_cogs"])
    )

    def operating_income(recognized, net_price, unit_cogs):
        return rest + recognized * (net_price - unit_cogs) - D(model["opex"]) - D(model["opex_delta"])

    def eps(**changes):
        op = operating_income(**(after | changes))
        return (op * (1 - D(model["tax_rate"])) + D(model["other_after_tax"])) / D(model["diluted_shares"])

    assert eps() == D(example["forecast"]["eps"]["revised"]) == D("0.6456")
    minimum = D(example["units_to_preserve_operating_income"])
    original = D(example["forecast"]["operating_income"]["baseline"])
    assert operating_income(**(after | {"recognized": minimum - 1})) < original
    assert operating_income(**(after | {"recognized": minimum})) >= original
    limits = example["single_driver_thresholds_units_and_cents"]
    assert limits == {"recognized": "1221154", "net_price": "98.46", "unit_cogs": "71.54"}
    for name, step in (("recognized", D("-1")), ("net_price", D("-0.01")), ("unit_cogs", D("0.01"))):
        boundary = D(limits[name])
        assert eps(**{name: boundary + step}) < target <= eps(**{name: boundary})


def test_asml_timing_only_moves_revenue_between_quarters():
    scenario = published()["asml_separate_timing_scenario"]
    assert scenario["purpose"] == "historical_replay"
    assert scenario["revenue_comparison"]["verdict"] == "baseline_only"
    cards = scenario["cards"]
    assert [row["link_id"] for row in cards] == ["acceptance", "acceptance"]
    assert [D(row["rows"]["revenue"]["delta"]) for row in cards] == [-150_000_000, 150_000_000]
