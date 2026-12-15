"""Offline, deterministic replay. Only the archived ASML inputs are historical."""

from pathlib import Path
import json
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from research.industry.selection.panels import RAW, read, replay, request
from research_app.api import create_app
from research_app.adapters import Fixture
from research_app.store import Store

HERE = Path(__file__).parent


def run():
    message = "柏河科技 指引 2025 年營收 10 至 12 億新台幣，毛利率 41% 至 43%。"
    example = dict(event_text=message, research_target="柏河科技", as_of="2025-04-02T00:00:00Z")
    book = json.loads((HERE / "sample.json").read_text()) | {"event_at": "2025-04-01T00:00:00Z"}
    with TemporaryDirectory() as tmp, patch.dict("os.environ", {"RESEARCH_BASELINE_FILE": ""}), TestClient(
        create_app(Store(Path(tmp) / "app.db"), Fixture())
    ) as client:

        def create(event):
            result = client.post("/events", json=event)
            result.raise_for_status()
            return "/reports/" + result.json()["report_id"] + "/revisions/1/forecast-translation"

        def apply(data):
            response = client.post(path + "/baselines", json=data)
            response.raise_for_status()
            return response.json()["forecast_translation"]["baselines"][0]

        path = create(example)
        before = client.get(path).json()["baselines"][0]
        with_history = apply(dict(book, rows=book["rows"][:1]))
        with_consensus = apply(book)
        assert before["values"]["gross_profit"] == "462000000" and "eps" not in before["values"]
        assert "eps_gap" not in with_history["event_update"]
        assert with_consensus["event_update"]["eps_gap"]["vs_mid"] == "0.296"
        assert with_consensus["event_update"]["stress_eps"]["relation"] == "overlap"
        event = json.loads(Path("research_app/examples/asml-earnings.json").read_text())
        historical = client.get(create(event)).json()["baselines"]
    raw = read(RAW / "a3.json")
    v20 = {k: replay(request(2), k, raw[k], True)["forecast_translation"]["baselines"] for k in raw}
    return {
        "illustrative_only": {
            "event": example,
            "event_at": book["event_at"],
            "news_only": before,
            "with_history": with_history,
            "with_history_and_consensus": with_consensus,
        },
        "archived_asml_plan": historical,
        "v20_archived_prompts": v20,
    }


if __name__ == "__main__":
    (HERE / "results.json").write_text(
        json.dumps(run(), indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
    )
