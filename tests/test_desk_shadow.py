from copy import deepcopy
from statistics import median

import pytest

from research_app import analyst_v3 as model
from research_app.desk import intake, shadow, workflow
from research_app.desk.examples import example


def make(n=2):
    data = example()["data"]
    data["packet"]["sales"]["observations"] = data["packet"]["sales"]["observations"][
        :n
    ]
    return model.Input(**data)


@pytest.mark.parametrize("n", [0, 1])
def test_shadow_off_without_two_months(n):
    data = make(n)
    report = model.forecast(data)
    r = shadow.compare(data, report)
    assert (
        r["reason"] == "months" and r["eps"] == report["v3"]["eps"] and not r["applied"]
    )


@pytest.mark.parametrize("margin", [-4, 14, 88])
def test_shadow_only_changes_margin(margin):
    data = make()
    report = model.forecast(data)
    report["v3"]["gross_pct"] = margin
    old = deepcopy(report)
    r = shadow.compare(data, report)
    bound = median([margin, 100 * 146 / 1040, 100 * 114 / 920])
    assert r["gross_pct"] == pytest.approx(bound)
    assert old == report and not r["published"]
    if margin != bound:
        f = report["v3"]
        assert r["eps"] == pytest.approx(
            f["revenue_m"]
            * (bound - f["cost_pct"] + f["below_pct"])
            / (100 * report["shares_m"])
        )
    else:
        assert r["eps"] == report["v3"]["eps"]


def test_no_shares_and_independent_guidance():
    data = make()
    report = model.forecast(data)
    report["shares_m"] = None
    report["v3"]["eps"] = None
    assert shadow.compare(data, report)["eps"] is None
    data = make()
    data.packet.guide = shadow.analyst_numbers.Guidance(
        gross_pct=(11, 12), locator="example"
    )
    assert shadow.compare(data, model.forecast(data))["reason"] == "guidance"


def test_retrieval_respected():
    sub = workflow.Submission(**example(), request_id="shadow-example")
    r = workflow.generate(sub, [])
    assert r["v6_shadow"]["reason"] == "guidance"
    assert r["v6_shadow"]["eps"] == r["v3"]["eps"]
    original = workflow.generate(sub.model_copy(update={"budget": 0}), [])
    assert original["v6_shadow"]["reason"] is None
    assert original["v3"] == model.forecast(sub.data)["v3"]


def test_threshold_and_month_totals():
    _, _, _, proof = intake.convert(intake.template())
    for row in proof["quarters"]:
        assert row["monthly_total_m"] == pytest.approx(row["revenue_m"])
        assert row["limit_m"] == max(5, row["monthly_total_m"] * 0.001)
