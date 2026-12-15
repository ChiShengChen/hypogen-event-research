"""Recreate the six review cards from archived V20 answers and the two financial examples."""

from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import json
from pathlib import Path
from unittest.mock import patch

from research.industry.forecast.demo import generate
from research.industry.selection.panels import RAW, read, replay, request
from research_app.forecast_translation import Model
from research_app.reverse_consensus import manual

HERE = Path(__file__).parent
PICKS = (("S1", "F1"), ("S1", "F2"), ("S3", "F1"), ("S2", "F1"), ("S4", "F2"), ("D10", "F1"))
TARGET = "0.65"


def supplier_case(preview):
    inputs = preview["inputs"]["case"]
    reference = {"mid": TARGET, "provider": "虛構 EPS 目標", "source": "https://example.org/demo"}
    (group,) = manual(inputs["key"], Model.model_validate(inputs["model"]), reference)
    practical = {}
    for check in group["checks"]:
        quantum = Decimal("1" if check["driver"] == "recognized" else "0.01")
        rounding = ROUND_CEILING if check["direction"] == "at_least" else ROUND_FLOOR
        practical[check["driver"]] = str(Decimal(check["threshold"]).quantize(quantum, rounding=rounding))
    return {
        "illustrative_only": True,
        "assumed_eps_target": TARGET,
        "case": inputs,
        "forecast": preview["rows"],
        "falsifier": preview["falsifier"],
        "units_to_preserve_operating_income": str(
            Decimal(preview["break_even_recognized"]).to_integral_value(rounding=ROUND_CEILING)
        ),
        "single_driver_thresholds_units_and_cents": practical,
        "reverse": group,
    }


def run():
    with patch.dict("os.environ", {"RESEARCH_BASELINE_FILE": ""}):
        examples = generate()
        deere = replay(request(0), "D10", read(RAW / "a1.json")["D10"], True)
    cases = {row["case"]: row["cards"] for row in examples["v20"]}
    cases["D10"] = deere["forecast_translation"]["cards"]
    cards = []
    for case, card_id in PICKS:
        (card,) = [c for c in cases[case] if c["id"] == card_id]
        cards.append({"case": case, "archive": "a1.json" if case == "D10" else "a3.json", "card": card})
    historical = examples["asml_historical"]
    return {
        "mode": "v20_archived_replay",
        "economic_selection": True,
        "cards": cards,
        "supplier_S2_F1": supplier_case(examples["illustrative_supplier"]),
        "asml_separate_timing_scenario": {
            "purpose": historical["request"]["purpose"],
            "cards": historical["cards"],
            "revenue_comparison": historical["comparison"],
        },
    }


if __name__ == "__main__":
    (HERE / "results.json").write_text(
        json.dumps(run(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
