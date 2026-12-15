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


def test_v2_metadata_and_stance_prefix():
    from research_app.token_efficiency import V2, serialize

    identity = {"token_efficiency": V2}
    rows = [dict(id=f"d:{i}", document_id="d", paragraph=str(i), source="https://issuer/" + "a"*90,
                 quote=f"原文  {i}", obtained_at="2025-01-01", published_at="2024-12-01")
            for i in range(3)]
    strings = [serialize(dict(stance=side, evidence=rows), identity) for side in ("bull", "bear")]
    assert strings[0].rsplit('"stance"', 1)[0] == strings[1].rsplit('"stance"', 1)[0]
    assert strings[0].endswith('"stance":"bull"}')
    evidence = json.loads(strings[0])["evidence"]
    assert [dict(evidence["shared_by_all_paragraphs"], **r) for r in evidence["paragraphs"]] == rows
    rows[1]["source"] = "different"
    assert json.loads(serialize({"evidence": rows}, identity))["evidence"] == rows


def test_v2_live_receipts_and_key(monkeypatch):
    from research_app.token_efficiency import for_report

    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v2")
    monkeypatch.setenv("RESEARCH_LLM_API_KEY", "offline")
    monkeypatch.setenv("RESEARCH_LLM_MODEL", "offline")
    monkeypatch.delenv("RESEARCH_LLM_BASE_URL", raising=False)
    sent = []

    def post(url, **kwargs):
        sent.append(kwargs["json"])
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {
            "usage": {"prompt_tokens": 500, "prompt_tokens_details": {"cached_tokens": 100}},
            "choices": [{"message": {"content": json.dumps(REPLY)}}]
        })

    monkeypatch.setattr("research_app.adapters.httpx.post", post)
    engine = ScenarioLive()
    scoped = for_report(engine)
    for side in ["bull", "bear"]:
        scoped._generate(SupplyBatch, PROMPT, dict(DATA, stance=side))
    assert sent[0]["prompt_cache_key"] == sent[1]["prompt_cache_key"]
    assert sent[0]["messages"] != sent[1]["messages"]
    assert scoped.token_receipts == [
        dict(stage="SupplyBatch", input_tokens=500, cached_input_tokens=100, output_tokens=None)
    ] * 2
    assert not hasattr(engine, "token_receipts")
    assert for_report(engine).token_receipts == []
    monkeypatch.setenv("RESEARCH_LLM_BASE_URL", "https://example.invalid/v1")
    ScenarioLive()._generate(SupplyBatch, PROMPT, dict(DATA, stance="bull"))
    assert "prompt_cache_key" not in sent[-1]


def test_v2_codex_usage_published_once(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v2")
    monkeypatch.setenv("RESEARCH_MODE", "codex")
    monkeypatch.setenv("RESEARCH_SEARCH_MODE", "off")
    usage = dict(input_tokens=2110, cached_input_tokens=1024, output_tokens=450)
    calls = []

    def run(command, **kwargs):
        assert "--json" in command
        calls.append(command)
        Path(command[command.index("--output-last-message") + 1]).write_text(json.dumps(REPLY))
        return SimpleNamespace(returncode=0, stdout=json.dumps({"type": "turn.completed", "usage": usage}))

    monkeypatch.setattr("research_app.adapters.subprocess.run", run)
    db = Store(tmp_path / "reports")
    client = TestClient(create_app(db))
    data = {"text": "公司宣布季內調整交貨時程。", "as_of": "2025-01-01T00:00:00Z"}
    for _ in range(2):
        response = client.post("/events/auto?generation=v20", json=data)
        assert response.status_code == 200, response.text
        report = db.revision(response.json()["report_id"], 1)
        assert report["token_receipts"] == [dict(stage="SupplyBatch", **usage)]
    assert len(calls) == 1


@pytest.mark.parametrize("name", ["asml-earnings", "asml-q3", "nvidia-h20", "intel-high-na"])
def test_v2_reconstructs_every_visible_paragraph(name, monkeypatch):
    from research_app.research import build_context
    from research_app.schema import Event
    from research_app.supply_research import packet

    path = Path(__file__).resolve().parents[1] / "research_app/examples" / f"{name}.json"
    data = packet(build_context(Event.model_validate_json(path.read_bytes())), 6)
    original = json.dumps(data, ensure_ascii=False)
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v2")
    live = ScenarioLive()._messages(SupplyBatch, PROMPT, data)[1]["content"]
    codex = ScenarioCodex()._prompt(PROMPT, data).rsplit("\n\n", 1)[1]
    assert live == codex
    decoded = json.loads(live)
    packed = decoded["evidence"]
    if name != "intel-high-na":
        assert isinstance(packed, dict)
    if isinstance(packed, dict):
        decoded["evidence"] = [
            packed["shared_by_all_paragraphs"]
            | packed.get("by_document_id", {}).get(row["document_id"], {})
            | row for row in packed["paragraphs"]
        ]
    assert decoded == json.loads(original)
    assert json.dumps(data, ensure_ascii=False) == original
