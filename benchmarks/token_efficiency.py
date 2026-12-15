"""Count visible prompt tokens without model calls. Requires tiktoken."""

import os
from unittest.mock import patch

import tiktoken

from research.adaptive_generation.replay import event_for
from research_app import auto_questions, discrimination, supply_research
from research_app.adapters import ScenarioCodex, ScenarioLive, with_generation
from research_app.research import build_context


def inputs():
    for index in range(1, 16):
        case = f"D{index:02d}"
        report = build_context(event_for(case))
        data = auto_questions.context(report, 6)
        yield "v18", auto_questions.AutoBatch, auto_questions.PROMPT, data
        yield "v19", discrimination.TestedBatch, discrimination.PROMPT, data
        yield "v20", supply_research.SupplyBatch, supply_research.PROMPT, supply_research.packet(report, 6)


def measure():
    encoding = tiktoken.get_encoding("o200k_base")
    totals = {}
    for version, schema, instruction, data in inputs():
        for mode, adapter in (("live", ScenarioLive), ("codex", ScenarioCodex)):
            counts = []
            for setting in ("off", "on"):
                with patch.dict(os.environ, RESEARCH_TOKEN_EFFICIENCY=setting):
                    engine = with_generation(adapter(), version)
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
    print("version,mode,off,on,saved_percent,smaller_cases")
    for (version, mode), (before, after, smaller) in measure().items():
        print(f"{version},{mode},{before},{after},{100 * (before - after) / before:.2f},{smaller}")
