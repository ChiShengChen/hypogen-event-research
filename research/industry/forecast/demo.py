"""Replay two archived V20 questions and one paired, historical ASML scenario. No model or search."""

from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from research.industry.selection.panels import RAW, read, replay, request
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.forecast_translation import Translation, preview
from research_app.store import Store


def supplier(report):
    """Hypothetical assumption set, never registered or marked as a real observation."""
    return preview(
        report,
        Translation.model_validate(
            {
                "card_id": report["forecast_translation"]["cards"][0]["id"],
                "metric": "eps",
                "tolerance": "0.002",
                "case": {
                    "key": {
                        "issuer": "假設的第二供應商",
                        "metric": "eps",
                        "period_end": "2024-12-31",
                        "duration": "quarter",
                        "scope": "consolidated",
                        "currency": "TWD",
                        "basis": "IFRS",
                    },
                    "baseline_source": "教學情境，所有量價、成本、費用與稅率均為假設，無實際財報基準。",
                    "assumption": "品項當季認列量增加 20%，整批淨價下降 2%，單位銷貨成本由 70 升到 72 元，另多 50 萬元費用。",
                    "falsifier": "若同料號沒有新配額，或沒有在當季完成驗收認列，撤回當季轉單貢獻。",
                    "model": {
                        "revenue": "1000000000",
                        "gross_margin": "0.3",
                        "opex": "220000000",
                        "opex_delta": "500000",
                        "tax_rate": "0.2",
                        "diluted_shares": "100000000",
                        "other_after_tax": "0",
                        "before": {"recognized": "1000000", "net_price": "100", "unit_cogs": "70"},
                        "after": {"recognized": "1200000", "net_price": "98", "unit_cogs": "72"},
                    },
                },
            }
        ),
    )


def asml(client):
    example = json.loads(Path("research_app/examples/asml-earnings.json").read_text())
    plan = example["earnings_plan"]
    # Preserve original totals but express existing shipment assumptions as revenue before shifting one unit.
    for d in plan["drivers"]:
        if d["scenario"] == "base":
            shipment = d["shipment_changes"].pop("net_system_sales")
            deltas = d["segment_revenue_delta"]
            deltas["net_system_sales"] = str(
                Decimal(deltas["net_system_sales"])
                + shipment["incremental_recognized_units"] * Decimal(shipment["revenue_per_unit"])
            )
    plan["driver_links"] = [
        dict(
            id="acceptance",
            scenario="base",
            hypothesis_stance="bear",
            hypothesis_summary="一台系統延後一季認列",
            assumption="歷史情境假設每台 1.5 億歐元，固定各季利潤率、費用、稅率及股數。",
            evidence_ids=["asml-q3:guidance"],
            public_check="對照兩季系統收入、驗收與合併營收。",
            falsifier="若原客戶按時驗收或該季已有其他客戶接手認列，撤回遞延假設。",
            recognition_shift=dict(
                from_period="2024-12-31",
                to_period="2025-03-31",
                segment="net_system_sales",
                units=1,
                revenue_per_unit="150000000",
                recognition_basis="示範假設以驗收時點認列",
            ),
        )
    ]
    created = client.post("/events", json=example)
    created.raise_for_status()
    base = "/reports/" + created.json()["report_id"] + "/revisions/1"
    path = base + "/forecast-translation"
    cards = [c for c in client.get(path).json()["cards"] if c["origin"] == "link"]
    spec = dict(
        card_id=cards[0]["id"],
        metric="revenue",
        tolerance="300000000",
        purpose="historical_replay",
        deadline="2025-01-31T23:59:59Z",
        resolution_source="ASML 2024 Q4 公告合併淨營收",
    )
    saved = client.post(path + "/register", json=spec)
    saved.raise_for_status()
    frozen = saved.json()
    actual = dict(
        status="reported",
        key=frozen["key"],
        document=next(d for d in example["documents"] if d["id"] == "asml-q4"),
        paragraph_id="actual",
        value="9263000000",
        note="教材回放。事後選定假設與區間，無法由總營收證實個別設備的驗收日期。",
    )
    result = client.post(base + "/forecasts/" + frozen["id"] + "/resolve", json=actual)
    result.raise_for_status()
    return {
        "cards": cards,
        "request": spec,
        "frozen": frozen["translation"],
        "observation": actual,
        "comparison": result.json()["comparison"],
    }


def generate():
    raw = read(RAW / "a3.json")
    reports = {key: replay(request(2), key, raw[key], True) for key in ("S1", "S2", "S3", "S4")}
    with TemporaryDirectory() as tmp, TestClient(
        create_app(Store(Path(tmp) / "demo.db"), Fixture())
    ) as client:
        return {
            "v20": [dict(case=k, cards=r["forecast_translation"]["cards"]) for k, r in reports.items()],
            "illustrative_supplier": supplier(reports["S2"]),
            "asml_historical": asml(client),
        }


if __name__ == "__main__":
    Path(__file__).with_name("examples.json").write_text(
        json.dumps(generate(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )
