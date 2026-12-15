"""Offline comparison. Freeze all old model outputs, vary only the relationship layer."""

import json
from pathlib import Path

from research.adaptive_generation.v18.design import CASES, event_for, load, write
from research.adaptive_generation.v18.examples import sample
from research.adaptive_generation.v19 import design as v19
from research_app.adapters import ScenarioCodex, with_generation
from research_app.auto_intake import AutoInput, to_event
from research_app.auto_questions import AutoBatch, compile_batch, context
from research_app.competing import IndustryReview
from research_app.industry import discover, lines
from research_app.research import build_context, build_report

HERE = Path(__file__).resolve().parent
CHIP = "某大型雲端服務商宣布推出自研 AI 晶片。"
NAMES = dict(D04="Spotify", D06="Duolingo", D10="Deere", D12="FedEx", asml="ASML", costco="Costco")


class Replay(ScenarioCodex):
    def __init__(self, key):
        self.identity = dict(mode="codex", model="industry-frozen-replay", prompt_version=12)
        self.key = key

    def _generate(self, schema, instruction, data):
        if schema is AutoBatch:
            answer = load("v18")[self.key] if self.key in CASES else load(self.key)
        else:
            answer = load(self.key)[data.get("stance", "review")]
            if schema is IndustryReview:
                answer = dict(answer, links=[])  # The old review did not extract extra edges.
        return schema.model_validate(answer)


def run(key, enabled):
    event = event_for(key) if key in CASES else to_event(sample(key))
    event = event.model_copy(update={"perspective_count": 2 if key in CASES else 4, "industry": enabled})
    return build_report(event, with_generation(Replay(key), "v18"))["auto_questions"]


def compare(key):
    a, b = run(key, False), run(key, True)
    assert a["limit"] == b["limit"]

    def selected(auto):
        return [
            dict(
                question=q["question"],
                axis=q["axis"],
                evidence_ids=q["evidence_ids"],
                rank=q["rank"],
                origin=q.get("basis", "archived"),
                relation=q.get("relation"),
            )
            for q in auto["selected"]
        ]

    before, after = selected(a), selected(b)
    return dict(
        case=NAMES[key],
        limit=b["limit"],
        before=before,
        after=after,
        dropped=[p["question"] for p in before if p["question"] not in {q["question"] for q in after}],
        routes=[
            dict(
                id=r["id"],
                basis=r["basis"],
                path=r["path"],
                relation=r["relation"],
                evidence_ids=r["evidence_ids"],
            )
            for r in b["industry"]["routes"]
        ],
    )


def check_v19():
    """Ensure no fixed rule can promote an unresolved or absent model question."""
    from research_app.discrimination import TestedBatch
    from research.adaptive_generation.v19.panels import replay

    class StrictReplay(Replay):
        def _generate(self, schema, instruction, data):
            assert schema is TestedBatch and "industry" in data
            group = int(self.key in v19.GROUPS[1])
            return schema.model_validate(v19.raw(f"v19_{group}")[self.key])

    results = []
    for key in v19.CASES:
        event = to_event(v19.sample(key).model_copy(update={"industry": True}))
        old = replay(key, "v19")["auto_questions"]
        auto = build_report(event, with_generation(StrictReplay(key), "v19"))["auto_questions"]
        same = all(auto[k] == old[k] for k in ("selected", "pending", "rejected", "action"))
        assert same and all("audit" in row for row in auto["selected"])
        results.append(
            dict(
                case=key,
                target=auto["target"],
                selected=len(auto["selected"]),
                pending=len(auto["pending"]),
                unchanged=same,
                leads=[r["relation"] for r in auto["industry"]["routes"]],
            )
        )
    return results


def archive():
    return json.loads(
        (HERE.parents[1] / "docs/guidance-table/scenario-draft.json").read_text(encoding="utf-8")
    )


def demo(report):
    """Inspect just the deterministic probes. Empty model pool, no synthetic evidence."""
    empty = AutoBatch(
        event_type="展示",
        target=report["target"],
        horizon=report["horizon"],
        summary="只展示路徑",
        candidates=[],
        gaps=[],
    )
    return compile_batch(empty, dict(context(report, 6), industry=discover(report)), 6)


def render(title, note, auto):
    selected = {r["route_id"]: r["rank"] for r in auto["selected"]}
    header = [
        f"# {title}",
        "",
        note,
        "",
        "下表只執行產業規則，模型候選池留空。優先順序由固定規則產生，並列時沒有唯一首選。",
        "",
        "| 順位 | 方向 | 查核路徑 | 主問 |",
        "|---|---|---|---|",
    ]
    graph = auto["industry"]
    for r in sorted(graph["routes"], key=lambda r: selected.get(r["id"], 99)):
        header.append(
            f"| {selected.get(r['id'], '候補')} | {r['label']} | {' → '.join(r['path'])} | "
            f"{r['check']['question']} |"
        )
    return "\n".join(header + lines(graph)) + "\n"


def outputs():
    chip = build_context(to_event(AutoInput(text=CHIP, as_of="2024-10-15T23:59:59Z")))
    return {
        "CHIP.md": render("自研晶片，誰的用量和利潤會改變？", "唯一輸入為「" + CHIP + "」", demo(chip)),
        "ASML.md": render(
            "ASML，哪些關係值得查核？",
            "沿用[封存的情境報告](../../docs/guidance-table/scenario-draft.json)。"
            "從既有標註重建路徑，未重新搜尋或抽取公司。",
            demo(archive()),
        ),
    }


if __name__ == "__main__":
    results = [compare(key) for key in NAMES]
    write(HERE / "results.json", results)
    write(HERE / "v19.json", check_v19())
    for name, content in outputs().items():
        (HERE / name).write_text(content, encoding="utf-8")
    for row in results:
        print(
            row["case"],
            len(row["before"]),
            len(row["after"]),
            len(row["routes"]),
            [q["relation"] or q["axis"] for q in row["after"]],
            row["dropped"],
        )
