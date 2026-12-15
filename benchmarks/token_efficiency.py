"""Count visible prompt tokens without model calls. Requires tiktoken."""

import os
from unittest.mock import patch

import tiktoken

from research.adaptive_generation.replay import event_for
from research.adaptive_generation.v18.design import CASES, Frozen, load
from research_app import auto_questions, discrimination, supply_research
from research_app.adapters import ScenarioCodex, ScenarioLive, with_generation
from research_app.research import build_context, build_report


class Replay(Frozen):
    """Record all four drafts, review and final question inputs from a frozen event."""

    def __init__(self, key, answer):
        super().__init__(key, answer)
        self.requests = []

    def _generate(self, schema, instruction, data):
        self.requests.append((schema, instruction, data))
        return super()._generate(schema, instruction, data)


def inputs():
    for index in range(1, 16):
        case = f"D{index:02d}"
        report = build_context(event_for(case))
        data = auto_questions.context(report, 6)
        yield "v18", auto_questions.AutoBatch, auto_questions.PROMPT, data
        yield "v19", discrimination.TestedBatch, discrimination.PROMPT, data
        yield "v20", supply_research.SupplyBatch, supply_research.PROMPT, supply_research.packet(report, 6)

    answers = load("v18")
    for case in CASES:
        engine = with_generation(Replay(case, answers[case]), "v18")
        event = event_for(case).model_copy(update={"perspective_count": 2})
        build_report(event, engine)
        assert len(engine.requests) == 6
        for schema, instruction, data in engine.requests:
            yield "v18-replay", schema, instruction, data


def measure():
    encoding = tiktoken.get_encoding("o200k_base")
    totals = {}
    for version, schema, instruction, data in inputs():
        for mode, adapter in (("live", ScenarioLive), ("codex", ScenarioCodex)):
            counts = []
            for setting in ("off", "on"):
                with patch.dict(os.environ, RESEARCH_TOKEN_EFFICIENCY=setting):
                    engine = with_generation(adapter(), version.removesuffix("-replay"))
                if mode == "live":
                    parts = [message["content"] for message in engine._messages(schema, instruction, data)]
                else:
                    parts = [engine._prompt(instruction, data)]
                counts.append(sum(len(encoding.encode_ordinary(part)) for part in parts))
            row = totals.setdefault((version, mode), [0, 0, 0])
            row[0] += counts[0]
            row[1] += counts[1]
            row[2] += counts[1] < counts[0]
    return totals


if __name__ == "__main__":
    print("version,mode,off,on,saved_percent,smaller_prompts")
    for (version, mode), (before, after, smaller) in measure().items():
        print(f"{version},{mode},{before},{after},{100 * (before - after) / before:.2f},{smaller}")
