"""Three-arm frozen quick-input packets. No product or historical answer is modified."""

import hashlib
import json
from pathlib import Path
import sys

from benchmarks.linkage_depth_cases import CASES as LINKS
from research.adaptive_generation.v19 import design as original
from research_app.auto_intake import AutoInput, to_event
from research_app.auto_questions import context
from research_app.industry import PROMPT, discover
from research_app.research import build_context

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
GROUPS = (*original.GROUPS, ("S1", "S2", "S3", "S4"))
CASES = sum(GROUPS, ())
ARMS = ("v18", "v19", "industry")
ORDER = (("v19", "industry", "v18"), ("industry", "v18", "v19"), ("v18", "v19", "industry"))
FORMAT = """這次有四份獨立輸入。每份只讀取自己的 data。對每份分開執行 instruction，若適合請每案提出兩個精簡而機制不同的候選，最終最多展示兩題。所有資訊用繁體中文，簡潔但把條件交代清楚。只返回 JSON，以四個案號為鍵，每一案的值分別符合 response_schema。不加其他欄位。"""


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


def event(case, arm):
    return to_event(sample(case).model_copy(update={"industry": arm == "industry"}))


def packet(group, arm):
    schema, instruction = original.ARMS["v18" if arm == "v18" else "v19"]
    inputs = {}
    for key in GROUPS[group]:
        report = build_context(event(key, arm))
        inputs[key] = context(report, 2)
        if arm == "industry":
            inputs[key]["industry"] = discover(report)
    return dict(
        instruction=instruction + (PROMPT if arm == "industry" else ""),
        format=FORMAT,
        data=inputs,
        response_schema=schema.model_json_schema(),
    )


def jobs():
    for i, arms in enumerate(ORDER):
        for j, arm in enumerate(arms):
            yield f"g{i*3+j+1}", i, arm


def prepare(where):
    where.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for job, group, arm in jobs():
        p = packet(group, arm)
        write(where / f"{job}.json", p)
        manifest[job] = dict(arm=arm, cases=GROUPS[group], sha256=digest(p), chars=len(compact(p)))
    write(HERE / "requests.json", manifest)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
