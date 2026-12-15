"""Generate blind, rotated review packets. The package includes neither treatment labels nor audit results."""

from pathlib import Path
from random import Random
from unittest.mock import patch
import sys

from research_app import enrichment as plus
from .design import ARMS, CASES, RAW, PANEL_LIMIT, GENERATE_LIMIT, old, digest, save, read
from .pipeline import allocation, base, enriched, tasks, tokens

AXES = ("經濟機制", "比較基準", "翻轉與反證", "競爭解釋", "公開可查性", "財報可驗證性")
RUBRIC = """你是獨立產業研究評審。僅用所列公告摘要和匿名題卡，判斷一小時內最值得查證、足以改變營運估計的假說。勿猜版本、勿討論分組、不依字數、欄位數或語氣加分。對每卡按六軸獨立給整數0–4，0缺失或錯誤，1籠統，2有機制但缺關鍵條件，3具體可用而有限制，4精確可執行。主題與查核問題同等對待。
機制看誰支付、收入扣哪些成本。比較基準要有無事件或可比對照，空話不給分。翻轉與反證應同口徑、能改估，未公布不算反證。競爭解釋須能解釋相同結果且可區分。公開可查性重視實際可得的指標、時間與來源，避免假定私人訂單明細可得。財報可驗證性看能否核對科目、期間、營運變數與影響方向或量級，泛用公式無額外分，若錯配要扣分。另標是否有無依據的事實性數字，推導正確或明確條件假設不算。
每案各組按展示順序逐張評，完全相同的組只出現一次。只輸出 JSON 物件，第一層鍵為案號，第二層鍵為畫面代碼，值為每卡一列的陣列，每列固定為 [經濟機制,比較基準,翻轉與反證,競爭解釋,公開可查性,財報可驗證性,無依據數字0或1,一句精簡理由]。"""


def display(data, record=None, financial=False):
    cards = []
    for i, c in enumerate(data["cards"]):
        row = [
            c.get(k)
            for k in (
                "prediction",
                "mechanism",
                "condition",
                "baseline",
                "public_check",
                "invalidation",
                "rival",
                "financial_effect",
            )
        ]
        if record:
            item = record["items"][i]
            if item["accepted"]:
                row.extend(item["supplement"].values())
                if financial:
                    f = item["finance"]
                    row.extend([f["formula"], f["resolution"]["missing"], f["financial_impact"]])
        cards.append([part for part in row if part])
    return cards


def build(*, frozen=True):
    # The submitted blind packets predate the FY25 parser repair.
    if frozen:
        with patch.object(plus, "numbers", plus.literal_numbers):
            return _build()
    return _build()


def _build():
    packets = [tasks(i) for i in range(2)]
    replies = [read(RAW / f"s{i}.json") for i in range(2)]
    outputs = {}
    for i, key in enumerate(CASES):
        record = outputs[key] = {}
        for j, version in enumerate(("v12", "v20")):
            n = (i + j) % 2
            p = packets[n]
            reply = replies[n].get(key, {})
            original, cost, error = base(key, version)
            data = p["data"].get(key, {"cards": []})
            run = record[version] = dict(cost=cost, display=display(data), reason=error)
            extra = (
                dict(input=allocation(p, key, "data"), output=tokens({key: reply})) if data["cards"] else {}
            )
            above = extra.get("output", 0) > 1200 or sum(cost.values()) + sum(extra.values()) > GENERATE_LIMIT
            _, rep = enriched(key, version, data, reply, "over_budget" if above else None)
            audit = rep.get("v21") if rep else None
            show = display(data, audit, version == "v20")
            if tokens(show) > PANEL_LIMIT:
                # Never truncate a card mid-argument or expose an unpaired original.
                _, rep = enriched(key, version, data, reply, "panel_limit")
                audit = rep["v21"]
                show = display(data, audit, version == "v20")
            assert tokens(run["display"]) <= PANEL_LIMIT and tokens(show) <= PANEL_LIMIT
            record[version + "_plus"] = dict(cost=cost, extra=extra, display=show, audit=audit)
    return outputs


def blinded(outputs, judge):
    panel = {}
    allocation = {}
    for key in CASES:
        order = list(ARMS)
        Random("V21-position-" + key).shuffle(order)
        order = order[judge:] + order[:judge]
        codes = allocation[key] = {}
        groups = {}
        for label, arm in zip("ABCD", order, strict=True):
            cards = outputs[key][arm]["display"]
            if not cards:
                codes[arm] = None
                continue
            code = next((k for k, v in groups.items() if cards == v), label)
            codes[arm] = code
            groups[code] = cards
        panel[key] = dict(facts=old.facts(key), groups=groups)
    return dict(instruction=RUBRIC, events=panel), allocation


if __name__ == "__main__":
    outputs = build()
    for k, v in outputs.items():
        print(
            k,
            [
                (
                    a,
                    tokens(r["display"]),
                    [x["reason"] or "ok" for x in (r.get("audit") or {}).get("items", [])],
                )
                for a, r in v.items()
            ],
        )
    for i in range(3):
        packet, order = blinded(outputs, i)
        save(Path(sys.argv[1]) / f"r{i}.json", packet)
        print(i, digest(packet), tokens(packet))
