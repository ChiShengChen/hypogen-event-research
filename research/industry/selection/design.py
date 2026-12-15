"""Same twelve quick inputs as PR 125. Generate once for all three selection policies."""

import hashlib
import json
from pathlib import Path
import sys

from benchmarks.linkage_depth_cases import CASES as LINKS
from research.adaptive_generation.v19 import design as original
from research_app.auto_intake import AutoInput, to_event
from research_app.supply_research import packet, PROMPT, SupplyBatch
from research_app.research import build_context

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
GROUPS = (*original.GROUPS, ("S1", "S2", "S3", "S4"))
CASES = sum(GROUPS, ())
ARMS = ("v20", "first", "economic")
FORMAT = """這次有四份獨立輸入。每份只讀取自己的 data，分開執行 instruction。每案若適合請提出兩個機制不同的 candidates，三條互不重複的 paths，可少給。最終各區最多展示兩題。使用繁體中文，簡潔但把條件交代清楚。只返回 JSON，以四個案號為鍵，各值分別符合 response_schema。"""


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def digest(obj):
    return hashlib.sha256(compact(obj).encode()).hexdigest()


def sample(case):
    if case in original.CASES:
        return original.sample(case)
    if case in ("S1", "S2"):
        text = {
            "S1": "某大型雲端服務商宣布推出自研 AI 晶片。",
            "S2": "某車用連接器廠因停電宣布主廠停線四週。車廠表示手上還有六週庫存，第二供應商已完成認證，未公布本季分單。",
        }[case]
        day = "2024-10-15T23:59:59Z"
    elif case == "S3":
        e = LINKS["H-02"]["event"]
        text = "".join(x for k, x in e["documents"][0]["paragraphs"].items() if k != "original")
        day = e["as_of"]
    else:
        assert case == "S4"
        e = read(HERE.parents[2] / "research_app/examples/asml-q3.json")
        text = "".join(e["documents"][0]["paragraphs"].values())
        day = e["as_of"]
    return AutoInput(text=text, as_of=day, max_questions=2)


def request(i):
    return dict(
        instruction=PROMPT,
        format=FORMAT,
        data={k: packet(build_context(to_event(sample(k))), 2) for k in GROUPS[i]},
        response_schema=SupplyBatch.model_json_schema(),
    )


def prepare(folder):
    folder.mkdir(exist_ok=True, parents=True)
    manifest = {}
    for i, cases in enumerate(GROUPS):
        p = request(i)
        write(folder / f"g{i+1}.json", p)
        manifest[str(i + 1)] = dict(cases=cases, sha256=digest(p))
    write(HERE / "requests.json", manifest)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
