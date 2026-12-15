"""Check both model boundaries, configuration and cache separation."""

import json
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from research_app.adapters import ScenarioCodex, ScenarioLive, configured_adapter, with_generation
from research_app.api import create_app
from research_app.store import Store
from research_app.supply_research import SupplyBatch, PROMPT

DATA = {"event_text": "A   B\n營收 1,000 元", "evidence": [{"id": "S:1", "quote": "價差：  3%"}]}
REPLY = dict(event_type="事件", target="公司", horizon="本季", summary="待核",
             candidates=[], paths=[], gaps=["待查"])


@pytest.mark.parametrize("mode", ["live", "codex"])
def test_config_and_cache(monkeypatch, mode):
    monkeypatch.setenv("RESEARCH_MODE", mode)
    monkeypatch.setenv("RESEARCH_HYPOTHESIS_VERSION", "v20")
    monkeypatch.delenv("RESEARCH_TOKEN_EFFICIENCY", raising=False)
    original = configured_adapter()
    assert "token_efficiency" not in original.identity
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "on")
    enabled = configured_adapter()
    assert enabled.identity == dict(original.identity, token_efficiency="compact-v1")
    assert with_generation(enabled, "v12").identity["token_efficiency"] == "compact-v1"
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "off")
    assert configured_adapter().identity == original.identity
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "typo")
    with pytest.raises(ValueError, match="RESEARCH_TOKEN_EFFICIENCY"):
        configured_adapter()


@pytest.mark.parametrize("setting", ["off", "on"])
def test_model_boundaries(monkeypatch, setting):
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", setting)
    monkeypatch.setenv("RESEARCH_LLM_MODEL", "offline")
    monkeypatch.setenv("RESEARCH_LLM_API_KEY", "offline")
    schema = SupplyBatch.model_json_schema()
    expected = json.dumps(DATA, ensure_ascii=False)
    expected_schema = json.dumps(schema)
    if setting == "on":
        expected = json.dumps(DATA, ensure_ascii=False, separators=(",", ":"))
        expected_schema = json.dumps(schema, ensure_ascii=False, separators=(",", ":"))

    def post(url, **kwargs):
        messages = kwargs["json"]["messages"]
        assert messages[0]["content"].endswith(expected_schema)
        assert messages[1]["content"] == expected
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {
            "choices": [{"message": {"content": json.dumps(REPLY)}}]
        })

    def run(command, **kwargs):
        assert kwargs["input"].endswith("\n\n" + expected)
        assert Path(command[command.index("--output-schema") + 1]).read_text() == expected_schema
        Path(command[command.index("--output-last-message") + 1]).write_text(json.dumps(REPLY))
        return SimpleNamespace(returncode=0, stdout="")

    monkeypatch.setattr("research_app.adapters.httpx.post", post)
    monkeypatch.setattr("research_app.adapters.subprocess.run", run)
    for adapter in (ScenarioLive(), ScenarioCodex()):
        assert adapter._generate(SupplyBatch, PROMPT, DATA) == SupplyBatch(**REPLY)
    assert ScenarioCodex().search(SupplyBatch, PROMPT, DATA) == (SupplyBatch(**REPLY), [])
    assert json.loads(expected) == DATA and json.loads(expected_schema) == schema


def test_workbench_cache_switch(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_MODE", "codex")
    monkeypatch.setenv("RESEARCH_SEARCH_MODE", "off")
    calls = []

    def generate(self, schema, instruction, data):
        calls.append(self.identity.get("token_efficiency"))
        return schema(**REPLY)

    monkeypatch.setattr(ScenarioCodex, "_generate", generate)
    client = TestClient(create_app(Store(tmp_path / "db")))
    ids = []
    for setting, profile in [("off", "off"), ("on", "compact-v1"), ("off", "off")]:
        monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", setting)
        assert client.get("/workbench/config").json()["token_efficiency"] == profile
        result = client.post("/events/auto?generation=v20", json={
            "text": "公司宣布季內調整交貨時程。", "as_of": "2025-01-01T00:00:00Z",
        })
        assert result.status_code == 200, result.text
        ids.append(result.json()["report_id"])
    assert ids[0] == ids[2] != ids[1]
    assert calls == [None, "compact-v1"]
