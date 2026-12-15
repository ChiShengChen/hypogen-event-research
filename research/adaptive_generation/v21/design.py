"""Rebuild the six event packets, reusing only the dated V17 proposals and cross-review."""

import hashlib
import json
from pathlib import Path
import sys

from research.adaptive_generation.v17.benchmark import design as old, replay
from research_app import supply_research
from research_app.adapters import with_generation
from research_app.research import build_report

HERE = Path(__file__).parent
RAW = HERE / "raw"
CASES = old.EVENTS
ARMS = ("v12", "v12_plus", "v20", "v20_plus")
GENERATE_LIMIT = 12000
PANEL_LIMIT = 1200


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(compact(value).encode()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def prior(key):
    adapter = with_generation(replay.Replay(key, old.review_input()["inputs"][key]), "v17")
    return build_report(old.event_for(key), adapter)


def request(label):
    if label == "g0":
        return old.generation("v12")
    group = int(label[1:]) - 1
    return dict(
        instruction=supply_research.PROMPT,
        format="限所列三案各自獨立回答。每案最多兩個 candidates、兩個 paths，可少給。回傳一個 JSON 物件，以案號為鍵，各值符合 response_schema。只用給定資料，勿搜尋。各欄精簡。",
        response_schema=supply_research.SupplyBatch.model_json_schema(),
        data={k: supply_research.packet(prior(k), 2) for k in CASES[3 * group : 3 * group + 3]},
    )


if __name__ == "__main__":
    for tag in ("g0", "g1", "g2"):
        value = request(tag)
        save(Path(sys.argv[1]) / f"{tag}.json", value)
        print(tag, digest(value))
