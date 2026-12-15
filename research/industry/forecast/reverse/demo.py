"""Exercise the forecast API with one fictitious issuer, two targets and the same product."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient
from research_app.api import create_app
from research_app.adapters import Fixture
from research_app.store import Store

HERE = Path(__file__).parent
EVENT = dict(
    research_target="柏河科技",
    event_text="柏河科技能否靠運算模組出貨成長達到今年的 EPS 目標？",
    as_of="2025-04-02T00:00:00Z",
)


def query(report):
    card = next(c for c in report["forecast_translation"]["cards"] if c["origin"] == "hypothesis")
    (base,) = report["forecast_translation"]["baselines"]
    return dict(
        card_id=card["id"],
        metric="eps",
        tolerance="0.01",
        case=dict(
            key=dict(base["key"], metric="eps"),
            baseline_source="虛構研究模型",
            assumption="認列量增至 220 萬件，售價、單位成本及費用固定。",
            falsifier="若未驗收，撤回當期增量。",
            model=dict(
                **base["inputs"],
                opex_delta="0",
                before=dict(recognized="2000000", net_price="100", unit_cogs="60"),
                after=dict(recognized="2200000", net_price="100", unit_cogs="60")
            ),
        ),
    )


def run():
    with TemporaryDirectory() as tmp, patch.dict(
        "os.environ", {"RESEARCH_BASELINE_FILE": str(HERE / "sample.json")}
    ), TestClient(create_app(Store(Path(tmp) / "tmp.db"), Fixture())) as client:
        created = client.post("/events", json=EVENT)
        created.raise_for_status()
        url = "/reports/" + created.json()["report_id"] + "/revisions/1"
        report = client.get(url).json()
        checks = report["forecast_translation"]["baselines"][0]["reverse_checks"]
        payload = query(report)
        preview = client.post(url + "/forecast-translation/preview", json=payload)
        preview.raise_for_status()
        result = preview.json()
        return dict(
            illustrative_only=True,
            event=EVENT,
            automatic=checks,
            manual=dict(
                model=payload["case"]["model"],
                eps=result["rows"]["eps"],
                break_even_recognized=result["break_even_recognized"],
                reverse_checks=result["reverse_checks"],
            ),
        )


if __name__ == "__main__":
    (HERE / "results.json").write_text(
        json.dumps(run(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
