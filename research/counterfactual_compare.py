"""Opt-in fixed-document comparison. No live inference without a positive --max-calls."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from research import counterfactual as cf
from research import counterfactual_benchmark as bench
from research import economic_eval as ev
from research import economic_eval_revise_control as generic
from research import economic_eval_revise_v4 as nr4
from research.counterfactual_run import write_once

TASK = (
    "這是合成的固定文件財務推理題。依目標、基準和原始範圍推導增量方向。additional 若提供同一變數的新值，"
    "用新值取代原始範圍。區間全正選 positive，全負選 negative，恆為零選 flat，其他選 unknown。"
    "用繁體中文填七欄，總長限四百字，交代支持與反對理由。無依據可留空。"
)
BRIDGE = (
    "保留相同目標。先列兩個讓增量符號相反的機制，求出關鍵未知量的損益兩平值。"
    "在其他輸入仍可能變動的條件下算出可行的上下界。分開一次性與經常性項目。"
    "只有直接證據足以排除反方才確定方向。可用的三套關係如下。\n"
    + "\n".join(f"{v[0]} = {v[3]}，{v[4]}" for v in cf.MECHANISMS.values())
)
REVIEWS = {"Ng": generic.PROMPT, "Nr4": nr4.PROMPT, "CF": BRIDGE}
DIRECTION = {"type": "string", "enum": ["positive", "negative", "flat", "unknown"]}


def compare(store: ev.Store, backbone: str) -> dict:
    model = ev.MODELS[backbone]
    tasks = bench.blind()
    write_once(store.root / "study.json", {
        "model": model, "tasks_sha256": cf.digest({"tasks": tasks}),
        "task": TASK, "reviews": REVIEWS, "suffix": ev.SUFFIX, "direction": DIRECTION,
        "card": ev.CARD_SCHEMA, "nr4": nr4.SCHEMA, "order": "cyclic",
    })
    predictions = {arm: {} for arm in ("N", *REVIEWS)}
    costs = dict.fromkeys(predictions, 0.)
    for i, item in enumerate(tasks):
        # Shared first call. Models never receive sibling tasks, truth, query rankings or predicted labels.
        draft = None
        order = list(REVIEWS)
        for arm in ["N"] + order[i % 3:] + order[:i % 3]:
            payload = {"evidence": {k: v for k, v in item.items() if k != "id"}}
            if draft is not None:
                payload["draft"] = draft
            schema = nr4.SCHEMA if arm == "Nr4" else ev.CARD_SCHEMA
            schema = ev._object(**schema["properties"], direction=DIRECTION)
            prompt = REVIEWS.get(arm, "") + TASK + ev.SUFFIX + json.dumps(payload, ensure_ascii=False)
            key = f"{item['id']}-{arm}"
            try:
                answer = store.call(key, model, prompt, schema)
            except ev.BudgetExhausted:
                return {"status": "incomplete", "new_calls": store.calls,
                        "completed_predictions": sum(map(len, predictions.values()))}
            if answer.get("direction") not in DIRECTION["enum"]:
                raise ValueError(f"invalid direction for {key}")
            receipt = store.read(f"calls/{key}.json")["receipt"]
            costs[arm] += ev.usd(receipt, model)
            predictions[arm][item["id"]] = answer["direction"]
            if arm == "N":
                draft = answer

    scores = {arm: bench.score(values) for arm, values in predictions.items()}
    contrasts = {}
    for other in ("N", "Ng", "Nr4"):
        differences = [int(a["all_correct"]) - int(b["all_correct"])
                       for a, b in zip(scores["CF"][1], scores[other][1], strict=True)]
        contrasts[other] = {"paired_difference": sum(differences) / len(differences),
                            "event_ci95": list(ev.bootstrap(differences, "cf-fixed-" + other))}
    report = {"status": "complete", "backbone": backbone, "mode": "synthetic-fixed-prompt-ablation",
              "scores": {a: s[0] for a, s in scores.items()}, "cf_vs": contrasts,
              "usd_equivalent_by_call_stage": costs, "predictions": predictions}
    write_once(store.root / "report.json", report)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--backbone", choices=ev.MODELS, required=True)
    p.add_argument("--max-calls", type=int, default=0, help="New calls allowed in this invocation. Zero is replay.")
    args = p.parse_args()
    if args.max_calls < 0:
        p.error("negative call budget")
    report = compare(ev.Store(args.out, max_calls=args.max_calls), args.backbone)
    print(json.dumps({k: v for k, v in report.items() if k != "predictions"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
