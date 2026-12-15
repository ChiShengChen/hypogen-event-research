"""Run the five recorded responses through the server's actual V17 compilation path."""
from copy import deepcopy
import json
from pathlib import Path

from research_app.adapters import ScenarioCodex, with_generation
from research_app.research import build_report
from research_app.schema import Event

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


class Replay(ScenarioCodex):
    def __init__(self):
        super().__init__()
        self.identity["model"] = "isolated-development-replay"
        self.calls = []
        self.responses = read("responses.json")

    def _generate(self, schema, instruction, data):
        self.calls.append(deepcopy(data))
        return schema.model_validate(self.responses[data.get("stance", "review")])


if __name__ == "__main__":
    report = build_report(Event.model_validate(read("costco.json")), with_generation(Replay(), "v17"))
    print(report["markdown"].rstrip())
