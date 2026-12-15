"""Generate matched packets from the historical summaries only."""

import json
from pathlib import Path
from random import Random
import sys

from research.adaptive_generation.replay import event_for
from research_app.auto_intake import AutoInput, to_event
from research_app.auto_questions import AutoBatch, PROMPT, context
from research_app.discrimination import TestedBatch, PROMPT as CONTRAST
from research_app.research import build_context

HERE = Path(__file__).resolve().parent
GROUPS = (("D04", "D06", "D10", "D12"), ("D01", "D05", "D07", "D11"))
CASES = GROUPS[0] + GROUPS[1]
ARMS = {"v18": (AutoBatch, PROMPT), "v19": (TestedBatch, CONTRAST)}
FORMAT = """這次有四份獨立輸入。每份只能讀取自己的 data。對每份分開執行 instruction，若適合請每案提出兩到三個精簡且不同機制的候選，最後只展示最多兩題。所有資訊用繁體中文，簡潔但把條件交代清楚。返回 JSON 物件，以案號為鍵，每個值各自符合 response_schema。"""


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def raw(name):
    return json.loads((HERE / "raw" / f"{name}.json").read_text(encoding="utf-8"))


def sample(key):
    event = event_for(key)
    return AutoInput(text=event.documents[0].paragraphs["1"], as_of=event.as_of, max_questions=2)


def data(key):
    return context(build_context(to_event(sample(key))), 2)


def request(group, arm):
    schema, instruction = ARMS[arm]
    return dict(
        instruction=instruction,
        format=FORMAT,
        data={k: data(k) for k in GROUPS[group]},
        response_schema=schema.model_json_schema(),
    )


def assignment(i, desk=False):
    rng = Random("desk-labels-v19" if desk else "discrimination-v19")
    mapping = {}
    # Each event occupies each side twice, and each judge sees each arm first four times.
    for block in GROUPS:
        order = list(block)
        rng.shuffle(order)
        for j, k in enumerate(order):
            arms = list(ARMS)
            if (i + j) % 4 < 2:
                arms.reverse()
            mapping[k] = dict(zip("AB", arms, strict=True))
    return mapping


if __name__ == "__main__":
    for n in range(2):
        for arm in ARMS:
            write(Path(sys.argv[1]) / f"{arm}_{n}.json", request(n, arm))
