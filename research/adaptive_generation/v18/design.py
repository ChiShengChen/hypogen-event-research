"""Freeze the visible analyst task; regenerate model packets from public inputs."""

import json, sys
from pathlib import Path
from random import Random
from research.adaptive_generation.replay import event_for
from research_app.adapters import ScenarioCodex, with_generation
from research_app.auto_questions import AutoBatch, Candidate, PROMPT, context
from research_app.hypothesis_questions import (
    PERSPECTIVE_PROMPT,
    PerspectiveBatch,
    validate_perspectives,
)
from research_app.hypothesis_tree import selected_context
from research_app.research import build_context, build_report

HERE = Path(__file__).resolve().parent
CASES = ("D04", "D06", "D10", "D12")
ARMS = ("native", "v12", "v16", "v17", "v18")


def load(name):
    return json.loads((HERE / "raw" / f"{name}.json").read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class Frozen(ScenarioCodex):
    def __init__(self, key, answer=None):
        self.identity = dict(mode="codex", model="matched-question-replay", prompt_version=12)
        self.replies = load(key)
        self.answer = answer
        self.seen = []

    def _generate(self, schema, instruction, data):
        self.seen.append(data)
        if schema is AutoBatch:
            assert instruction == PROMPT
            return schema.model_validate(self.answer)
        return schema.model_validate(self.replies[data.get("stance", "review")])


def packet(k, arm):
    event = event_for(k)
    if arm == "v18":
        report = build_report(event, with_generation(Frozen(k), "v17"))
        return {**context(report, 2), "candidate_limit": 2}
    return selected_context(build_context(event), []) | {"perspective_count": 2}


def task(arm):
    intent = "請依據每案公告提出兩個最有洞察、值得投資研究員花一小時查證的不同立場交易研究問題。"
    instruction = PROMPT if arm == "v18" else intent if arm == "native" else PERSPECTIVE_PROMPT
    common = """只用每案給定資料，不用外部資訊與事後知識。四案互相獨立。每案最多兩題，盡可能給兩題。每題以下展示欄位字串合計至多180字元：立場、基準前提、主問、反問、來源、指標及範圍、期間、兩組[解釋,觀察,判斷更新]。引用 S:1。繁體中文。輸出 JSON 物件，鍵為 D04、D06、D10、D12。"""
    fmt = """各案的值是含兩題的陣列，每題用固定長度陣列 [立場,基準前提,主問,反問,來源,指標及範圍,期間,[解釋一,預期觀察一,判斷更新一],[解釋二,預期觀察二,判斷更新二],["S:1"]]。所有字串非空，不用寫欄名。"""
    if arm == "v18":
        fmt = (
            """各案值為 {"event_type":"...","target":"...","horizon":"...","summary":"...","candidates":[問題物件,問題物件],"gaps":["..."]}。每個問題物件包含以下鍵，皆為非空字串，除了 proxy 為布林、evidence_ids 為 ["S:1"]。axis 限 price/volume/unit_cost/fixed_cost/mix/timing/substitution/bottleneck/expectations/second_order/financing/other。action 限 ask/wait，impact及effort 限 low/medium/high。展示欄位對應 stance, baseline, question, counter_question, source, scope及metric, period, [mechanism, expected, update], [rival, alternative, alternative_update]。完整問題鍵為 """
            + ",".join(Candidate.model_fields)
        )
    return dict(instruction=instruction, format=common + fmt, inputs={k: packet(k, arm) for k in CASES})


def mapping(k, i):
    order = list(ARMS)
    Random("v18-questions-" + k).shuffle(order)
    return dict(zip("ABCDE", order[i:] + order[:i], strict=True))


if __name__ == "__main__":
    for i, a in enumerate(ARMS):
        write(Path(sys.argv[1]) / f"in{i}.json", task(a))
