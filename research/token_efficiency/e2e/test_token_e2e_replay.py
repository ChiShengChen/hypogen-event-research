"""Local replay only. Never call a production backend during tests."""
import json
import pytest
pytest.importorskip("tiktoken", reason="V6 and V7 replay requires the optional tokenizer")

from research_app.adapters import ScenarioCodex
from research_app.schema import Event
from research.token_efficiency.e2e import native
from research.token_efficiency.e2e.run import HERE, FILES, PROFILES, log_path
from research.token_efficiency.e2e.score import verify


@pytest.mark.parametrize("natural", [True, False])
def test_complete_receipts(natural):
    summary = verify(natural)
    assert summary.keys() == PROFILES.keys()
    for row in summary.values():
        assert sum(row["stages"].values()) == row["total_tokens"]
        assert row["drafts"] + len(row["abstained"]) == 4
        assert row["accepted"] <= row["review_keep"] <= row["drafts"]


@pytest.mark.parametrize("name", ["off", "v2", "v5", "v6", "v7"])
def test_native_no_network(monkeypatch, name):
    records = {r["key"]: r for r in map(json.loads, log_path(True).read_text().splitlines())}
    raw = json.loads((HERE / "natural.json").read_text())[name]
    responses = iter(records[d] for d in raw["trace"])

    def fake(self, schema, instruction, data):
        record = next(responses)
        self.token_receipts.append(dict(stage=schema.__name__, cached_input_tokens=None,
                                        input_tokens=record["usage"]["prompt_tokens"],
                                        output_tokens=record["usage"]["completion_tokens"]))
        return schema.model_validate_json(record["answer"])

    monkeypatch.setattr(ScenarioCodex, "_generate", fake)
    result = native.run(Event.model_validate_json(FILES[0].read_bytes()), name, "offline-test")
    assert result["totals"]["input_tokens"] == raw["usage"]["prompt_tokens"]
    assert result["totals"]["output_tokens"] == raw["usage"]["completion_tokens"]
    assert result["totals"]["cached_input_tokens"] is None
    assert result["final"] == raw["final"]
