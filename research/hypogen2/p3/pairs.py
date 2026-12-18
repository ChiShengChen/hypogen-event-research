"""Hold P2's first unassisted choices fixed. No current observations are read to build review forms."""

import json
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from research.hypogen2.p2.blind import outputs, require, write
from research.hypogen2.p2.design import LABELS, UNITS, ordering, packets, read, render
from research_app import contrast
from research_app.enrichment import digest

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "p2"
JUDGES = ("u", "v")
RUBRIC = """請用繁體中文，獨立評讀每個測試對同一項查核是否真能區分兩種解釋。案例資訊僅供理解研究情境，不能自己為答案補寫新的假說。每個觀測量指第二季相對去年同季對營業利益的有號金額貢獻（正值提高利益，成本費用增加則為負）。只能取得指定的這一項，既有設計的單項為分解後的金額，可能依同口徑多個欄位計算。無法取得時須無條件保留未知。
D 需全部符合：題文給出兩個有不同經濟原因、可用於此情境的解釋，解釋可以是假設，但不能只把數字的增減改名。兩者必須分別導出同一個預定指標、同一範圍與期間下的互斥數值方向或區間。允許明示假設、相對主導和中間區。不能靠改查別項、偷換指標或事後猜另一方預期。相反符號本身不足。單項拒絕其中一個條件預期即可，不要求證實因果。
F 只有單方方向可以被指定分項推翻，另一方沒有不同經濟機制、缺少互斥預期或不適用題面。X 涉及錯誤口徑、額外必要的第二個判決指標或兩方皆無法查核。逐列編碼，請勿利用其他列或外部資料。
依序輸出 52 筆 JSON 陣列，每筆一個物件，欄位為 id、code（D/F/X）、reason（具體短評，約十至二十個中文字）。"""


def inputs():
    batches = packets()
    chosen = outputs(batches, read(OLD / "decisions.json")["answers"])
    events = {r["id"]: r["event"] for r in batches["x"]}
    rows = {}
    for sid, variants in chosen.items():
        control = variants["off"]
        pick = control["pick"]
        field = LABELS[sid[0]][pick]
        card = {
            "id": "F1",
            "question": field + "：" + control["test"],
            "mechanism": events[sid],
            "scope": "同一公司與合併範圍",
            "period": "本年第二季",
            "unit": UNITS[sid[0]],
            "origin": "selected",
        }
        draft = contrast.generate({}, card)
        plan = contrast.Plan.model_validate(draft["plan"])
        rules = contrast.rules(plan)
        test = "未產生可用提案"
        if draft["method"] == "local":
            test = (
                f"{plan.metric}（{plan.unit}）。比較基準為{plan.baseline}"
                f" 若{plan.upper_mechanism}，{plan.upper_reason}預期 > {plan.upper_cut:f}。"
                f" 若{plan.lower_mechanism}，{plan.lower_reason}預期 < {plan.lower_cut:f}。"
                f" 前提為{plan.assumption}限制為{plan.confounder}"
            )
        rows[sid] = {
            "event": events[sid],
            "field": field,
            "code": pick,
            "p2": control["test"],
            "p3": test,
            "plan": draft["plan"],
            "method": draft["method"],
            "rules": rules,
        }
    return rows


def forms(rows):
    mapping = {
        f"K{i + 1:02}": k
        for i, k in enumerate(
            ordering([(s, a) for s in rows for a in ("p2", "p3")], "p3-masks")
        )
    }
    items = [
        {
            "id": key,
            "event": rows[s]["event"],
            "field": rows[s]["field"],
            "test": rows[s][a],
        }
        for key, (s, a) in mapping.items()
    ]
    return mapping, {j: ordering(items, "p3-ballot-" + j) for j in JUDGES}


def manifest(batches):
    return {
        "instructions_sha256": sha256(RUBRIC.encode()).hexdigest(),
        "rows_sha256": {k: digest(v) for k, v in batches.items()},
    }


def export(folder):
    folder = Path(folder)
    folder.mkdir(exist_ok=True)
    rows = inputs()
    mapping, batches = forms(rows)
    for j, v in batches.items():
        (folder / f"{j}.txt").write_text(RUBRIC + "\n" + render(v), encoding="utf8")
    write(
        HERE / "pair_lock.json",
        {**manifest(batches), "mapping": mapping, "plans_sha256": digest(rows)},
    )


def evaluate(ratings):
    rows = inputs()
    mapping, batches = forms(rows)
    sealed = read(HERE / "pair_lock.json")
    require(
        sealed
        == {
            **manifest(batches),
            "mapping": {k: list(v) for k, v in mapping.items()},
            "plans_sha256": digest(rows),
        },
        "review forms changed",
    )
    codes = {k: {a: [] for a in ("p2", "p3")} for k in rows}
    for j in JUDGES:
        require(
            [r["id"] for r in ratings[j]] == [r["id"] for r in batches[j]],
            "unexpected review order",
        )
        for r in ratings[j]:
            require(
                r["code"] in ("D", "F", "X") and r["reason"].strip(), "invalid code"
            )
            sid, a = mapping[r["id"]]
            codes[sid][a].append(r["code"])
    settled = {r["id"]: r for r in read(OLD / "results.json")["cases"]}
    details = []
    for sid, r in rows.items():
        exposure = settled[sid]["actions"]["off"]
        require(exposure["pick"] == r["code"], "different P2 choice")
        value = exposure["observed"]
        decision = (
            "abstain"
            if r["method"] == "manual"
            else "missing"
            if value is None
            else contrast.classify(
                contrast.Plan.model_validate(r["plan"]), Decimal(str(value))
            )
        )
        details.append(
            {
                "id": sid,
                "field": r["field"],
                "codes": codes[sid],
                "observed": value,
                "decision": decision,
                "prompt": r["p2"],
                "pair": r["p3"],
                "source": r["plan"]["source"],
            }
        )
    stats = {}
    for family in ("S", "A"):
        selected = [d for d in details if d["id"][0] == family]
        data = {
            "n": len(selected),
            "decisions": dict(Counter(d["decision"] for d in selected)),
        }
        for arm in ("p2", "p3"):
            passed = [d for d in selected if d["codes"][arm] == ["D", "D"]]
            data[arm] = {
                "both_D": len(passed),
                "both_D_observed": sum(
                    d["observed"] is not None and d["observed"] != 0 for d in passed
                ),
                "same": sum(d["codes"][arm][0] == d["codes"][arm][1] for d in selected),
                "per_judge": [
                    sum(d["codes"][arm][i] == "D" for d in selected) for i in range(2)
                ],
            }
        stats[family] = data
    return {"panels": stats, "cases": details}


if __name__ == "__main__":
    result = evaluate(read(HERE / "ratings.json"))
    require(result == read(HERE / "pairs.json"), "stored result changed")
    print(json.dumps(result["panels"], ensure_ascii=False, indent=2))
