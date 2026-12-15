"""Replay the unedited answers through the same no-search V20 report builder."""

from hashlib import sha256
import json
from research_app.adapters import ScenarioCodex, with_generation
from research_app.auto_intake import to_event
from research_app.research import build_report
from .cases import CASES, HERE, request, payload


class Replay(ScenarioCodex):
    def __init__(self, key):
        self.identity = {"mode": "codex", "prompt_version": 12, "model": "hosted-replay"}
        self.key = key
        self.calls = []

    def _generate(self, schema, instruction, data):
        self.calls.append(data)
        assert request(self.key) == dict(
            instruction=instruction, data=data, response_schema=schema.model_json_schema()
        )
        return schema.model_validate_json((HERE / "raw" / f"{self.key}.json").read_bytes())

    def search(self, *args):
        raise AssertionError("unexpected network search")


def replay(key):
    adapter = with_generation(Replay(key), "v20")
    report = build_report(to_event(payload(key)), adapter)
    assert len(adapter.calls) == 1 and not report["evidence"]
    return report


def stats():
    result = {}
    for key in CASES:
        report = replay(key)
        supply = report["supply_research"]
        auto = report["auto_questions"]
        file = HERE / "raw" / f"{key}.json"
        draft = json.loads(file.read_text(encoding="utf-8"))
        model_input = json.dumps(request(key), ensure_ascii=False, indent=2) + "\n"
        result[key] = dict(
            input_sha256=sha256(model_input.encode()).hexdigest(),
            output_sha256=sha256(file.read_bytes()).hexdigest(),
            proposed_paths=len(draft["paths"]),
            retained_paths=[row["kind"] for row in supply["paths"]],
            signal_types=[s["code"] for s in supply["signals"]],
            supply_gaps=supply["gaps"],
            selected=len(auto["selected"]),
            pending=len(auto["pending"]),
            rejected=len(auto["rejected"]),
            searches=supply["search"]["calls"],
        )
    return result


if __name__ == "__main__":
    out = stats()
    (HERE / "results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    for k, r in out.items():
        print(k, r["proposed_paths"], r["retained_paths"], r["selected"], r["pending"], r["rejected"])
