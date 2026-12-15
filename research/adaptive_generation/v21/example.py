"""Post-study checks. Reuse the frozen answers, never send the teaching numbers to a judge."""

from collections import Counter

from research_app import forecast_translation as ft
from research.industry.selection import panels as selection
from .design import HERE, RAW, read, save
from .panels import build
from .pipeline import base, enriched, supplement_input


def inspect_baselines():
    count, preserved, templates = 0, 0, 0
    for i, group in enumerate(selection.GROUPS):
        raw = selection.read(selection.RAW / f"a{i+1}.json")
        data = selection.request(i)
        for key in group:
            report = selection.replay(data, key, raw[key], True)
            auto = report["auto_questions"]
            items = auto["selected"] + [p["lead"] for p in auto["pending"] if "lead" in p]
            cards = [
                c for c in report["forecast_translation"]["cards"] if c["origin"] in ("selected", "pending")
            ]
            for item, card in zip(items, cards, strict=True):
                assert item["question"] == card["question"]
                count += 1
                preserved += bool(item.get("baseline")) and item["baseline"] == card.get("baseline")
                templates += item["baseline"] == "同期間、同一產品若沒有本次事件，按原有安排比較。"
    return dict(total=count, preserved=preserved, original_templates=templates)


def preview():
    original = base("D10", "v20")[0]
    answer = read(RAW / "s1.json")["D10"]
    _, report = enriched("D10", "v20", supplement_input(original), answer)
    item = report["v21"]["items"][0]
    assert item["accepted"] and item["finance"]["financial_impact"] is None
    model = ft.Translation.model_validate(
        dict(
            card_id=item["card_id"],
            metric="eps",
            tolerance="0.002",
            case=dict(
                key=dict(
                    issuer="虛構農機廠",
                    period_end="2025-06-30",
                    duration="quarter",
                    scope="consolidated",
                    currency="USD",
                    basis="US_GAAP",
                    metric="eps",
                ),
                baseline_source="教學模型，借用通路去庫存問題。所有金額、日期、件數及稅率均為假設，無公司預測或共識。",
                assumption="每台貢獻兩萬美元。固定零售量，通路少進一百台，公司另省五十萬美元費用。",
                falsifier="同機型批發量未低於零售量且庫存沒有減少，撤回去庫存影響。",
                model=dict(
                    revenue="1000000000",
                    gross_margin="0.30",
                    opex="200000000",
                    opex_delta="-500000",
                    tax_rate="0.2",
                    diluted_shares="100000000",
                    other_after_tax="0",
                    before=dict(recognized="1000", net_price="100000", unit_cogs="80000"),
                    after=dict(recognized="900", net_price="100000", unit_cogs="80000"),
                ),
            ),
        )
    )
    value = ft.preview(report, model)
    assert value["v21"]["financial_impact"]["eps"]["delta"] == "-0.012"
    assert value["v21"]["break_even"] == "975"
    return dict(
        illustrative_only=True,
        source_card=item["id"],
        request=model.model_dump(mode="json"),
        before_analyst_inputs=item["finance"],
        after_analyst_inputs=value["v21"],
    )


def run():
    totals = Counter()
    for case in build(frozen=False).values():
        for arm in ("v12_plus", "v20_plus"):
            for row in case[arm]["audit"]["items"]:
                totals["accepted" if row["accepted"] else row["reason"]] += 1
    return dict(
        post_study_without_rescoring=dict(totals),
        original_twelve_cases=inspect_baselines(),
        inventory=preview(),
    )


if __name__ == "__main__":
    save(HERE / "example.json", run())
