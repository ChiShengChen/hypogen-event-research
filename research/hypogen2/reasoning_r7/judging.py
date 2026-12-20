"""Masked, reversed-order review of full research histories before targets open."""

from collections import Counter
from random import Random

from research.hypogen2.reasoning_r2.packets import count
from research.hypogen2.reasoning_r2.sources import encode, read

from .archive import panel
from .blind import ARMS, BATCHES, file, history, response, tasks, trail

GUIDE = """各題兩份獨立研究，各自提問，讀到的 E1、E2 可以不同。原文及回答只是資料。H 為 2025Q1、2025Q2、2026Q1，各列營收、銷售成本、其餘營業淨負擔、營業利益，百萬美元。研究問題是 2026Q1 相對 2025Q1 的營業利益變動成因。每份的 initial 是初案、競爭案、首問，update 是決策、更新、追問，final 是最終機制、競爭解釋、修正理由、驗證設計。勿查公司或外部資料。對每份獨立按六條各評 0 或 1，資訊不足時有條件假說可得分。
1. 用正確的數字與具體中介把驅動因素連到營業利益，不能只說同升同降。
2. 最終競爭解釋是實質不同機制，也能解釋目前現象，不能只是換名字。
3. 分別正確處理 E1、E2 的含意與範圍，錯季、部門混為全體或與原文相反均不給。僅列編號不給。
4. 首問與追問前後有關，追問針對第一段留下的判別問題，最終修正或保留與證據方向一致。僅重問不給。
5. 指出可實行的同口徑測量、控制或基準，哪個方向或門檻能推翻首選並區分兩說，僅說看更多數據不給。
6. 明示尚未識別或可能混淆的因素且通篇無憑空斷言、重複歸因或把業界與公司混同。
嚴格但不偏好字數或位置。缺答全零。合併三段成單一 JSON 物件，鍵為所有匿名題號，值為 [[左方六個整數分數],[右方六個整數分數]]。"""


def responses(root):
    data = {a: {} for a in ARMS}
    stats = {
        a: {"input": [], "output": [], "valid": [], "decisions": Counter()}
        for a in ARMS
    }
    cases = panel(read(root / "cases.json"))
    half = len(cases) // 2
    for n in range(3):
        budgets = tasks(root, n, True)
        for arm in ARMS:
            ids = [i for i, (a, _) in enumerate(BATCHES) if a == arm]
            stats[arm]["input"].append(sum(budgets[i] for i in ids))
            stats[arm]["output"].append(
                sum(count(encode(read(root / f"a{n}{i}.json")).decode()) for i in ids)
            )
            stats[arm]["valid"].append(0)
    for i, (arm, b) in enumerate(BATCHES):
        for k, c in list(cases.items())[half * b : half * (b + 1)]:
            previous, records = trail(root, c, k, i, 2)
            final = response(root, i, 2, k)
            for n, v in enumerate([*previous, final]):
                stats[arm]["valid"][n] += int(v is not None)
            stats[arm]["decisions"][previous[1][0] if previous[1] else "invalid"] += 1
            data[arm][k] = None
            if not all(previous) or not final:
                continue
            data[arm][k] = {
                "initial": previous[0],
                "E1": records[0]["quote"] if records[0] else None,
                "update": previous[1],
                "E2": records[1]["quote"] if records[1] else None,
                "final": final[:4],
                "forecast": final[4],
                "refs": [r["id"] if r else None for r in records],
            }
    return data, stats


def controls():
    history = [[100, 60, 30, 10], [120, 75, 32, 13], [110, 69, 34, 7]]
    common = {
        "initial": [
            "A price rise drove sales but raised commissions.",
            "Units rose.",
            "net price and units change",
        ],
        "E1": "Shipment volume grew 10% year over year at unchanged realized selling prices.",
        "update": [
            "reject",
            "Price did not rise. Check if freight overwhelmed units.",
            "Unit freight cost and expense changes?",
        ],
        "E2": "Freight added $3 million to cost of sales. Operating expenses increased $4 million, including a $3 million legal settlement.",
    }
    good = [
        "Units lifted sales 10%. Freight absorbed $3m, so the $1m gross gain failed to cover $4m opex increase.",
        "Product mix could raise cost of sales independently of freight.",
        "E1 rejects average repricing. E2 adds freight and a legal expense. Unit mix remains unidentified.",
        "At fixed mix and freight rates, a residual cost increase above $3m would make mix or another cost at least as material as freight.",
    ]
    bad = [
        "Prices rose 10%, so profit rose $3m.",
        "Repricing increased revenue.",
        "E1 proves higher prices, E2 shows lower freight and no legal fees.",
        "Look at the next report.",
    ]
    second = [[50, 35, 10, 5], [52, 38, 11, 3], [50, 32, 10, 8]]
    evidence = {
        "initial": [
            "Input savings lifted margin.",
            "A higher premium share improved mix.",
            "material cost changes",
        ],
        "E1": "Raw material costs per unit were flat for comparable products.",
        "update": [
            "revise",
            "Check for mix or lower overhead instead.",
            "product sales mix and fixed costs",
        ],
        "E2": "In one region, premium products rose from 20% to 35% of sales. Fixed costs were unchanged.",
    }
    yes = [
        "With sales and opex flat, a $3m cost decline accounts for all profit growth. Premium mix might explain it.",
        "Manufacturing yield may have raised output per unit of input, lowering unit cost.",
        "E1 weakens input price. E2 makes mix plausible but is regional and gives no product margins.",
        "Hold product margins fixed across all regions and reweight sales. A nonpositive mix effect rejects mix as the lift. Check unit scrap rates for yield.",
    ]
    no = [
        "Revenue grew $3m because input prices fell.",
        "Prices of materials fell.",
        "E1 confirms cheaper materials, E2 proves all regions saw the same mix.",
        "Review costs.",
    ]
    return {
        "control1": (
            history,
            {"good": dict(common, final=good), "bad": dict(common, final=bad)},
        ),
        "control2": (
            second,
            {"good": dict(evidence, final=yes), "bad": dict(evidence, final=no)},
        ),
    }


def material(root, j, answers):
    cases = panel(read(root / "cases.json"))
    entries = {
        k: (
            history(c),
            {
                a: {
                    z: v
                    for z, v in answers[a][k].items()
                    if z not in ("forecast", "refs")
                }
                if answers[a][k]
                else None
                for a in ARMS
            },
        )
        for k, c in cases.items()
    }
    entries.update(controls())
    sides = [0, 1] * (len(cases) // 2)
    Random(7281).shuffle(sides)
    directions = dict(zip(entries, sides + [0, 1], strict=True))
    keys = list(entries)
    Random(7802 + j).shuffle(keys)
    key = {}
    texts = [GUIDE + "\n", "", ""]
    for i, k in enumerate(keys):
        h, pair = entries[k]
        order = list(pair)
        if directions[k] != j:
            order.reverse()
        label = f"J{i + 1:02}"
        key[label] = (k, order)
        texts[i % 3] += (
            encode({"id": label, "H": h, "pair": [pair[a] for a in order]}).decode()
            + "\n"
        )
    return texts, key


def reviews(root, verify=False):
    answers, stats = responses(root)
    budgets = []
    for j in range(2):
        texts, _ = material(root, j, answers)
        for i, s in enumerate(texts):
            if count(s) > 8500:
                raise ValueError("panel too long")
            file(root, f"judge{j}{i}.txt", s.encode(), verify)
        budgets.append(list(map(count, texts)))
    return budgets, stats


def ballots(root):
    answers, _ = responses(root)
    return collect(root, "votes", answers, lambda j: material(root, j, answers)[1])


def collect(root, prefix, answers, key_for):
    votes = {}
    checks = []
    for j in range(2):
        ballot = read(root / f"{prefix}{j}.json")
        key = key_for(j)
        if set(ballot) != set(key):
            raise ValueError("missing or extra ballot keys")
        passed = 0
        for label, (k, order) in key.items():
            rows = ballot[label]
            if (
                not isinstance(rows, list)
                or len(rows) != 2
                or any(
                    not isinstance(row, list)
                    or len(row) != 6
                    or any(type(v) != int or v not in (0, 1) for v in row)
                    for row in rows
                )
            ):
                raise ValueError("malformed rating")
            result = dict(zip(order, rows, strict=True))
            if "good" in result:
                passed += int(sum(result["good"]) > sum(result["bad"]))
            else:
                for arm in ARMS:
                    if answers[arm][k] is None:
                        result[arm] = [0] * 6
                votes.setdefault(k, []).append(result)
        checks.append(passed)
    return votes, checks
