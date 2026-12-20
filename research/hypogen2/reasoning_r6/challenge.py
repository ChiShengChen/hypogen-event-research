"""Exploratory query selection in a stated finite model, independent of actual outcomes."""

from collections import Counter
from itertools import product
from random import Random
from statistics import mean

from research.hypogen2.reasoning_r2.packets import count
from research.hypogen2.reasoning_r2.score import effect
from research.hypogen2.reasoning_r2.sources import encode, read
from research_app.mechanism_research import value_of_evidence

from .blind import ARMS, BATCHES, file
from .score import totals

COMMON = """各題互相獨立，節錄為真實季報，另設決策遊戲。只按給定的模擬參數決策，參數與真實公司無關。研究 channel 對營業利益的貢獻是否為正。六個可能世界，每列 W=[先驗權重,原文似然因子,另份產業訊號的條件似然因子,貢獻,A陽性率分子,B陽性率分子,C陽性率分子]，前三項相乘即相對權重，陽性率分母皆4。檢測名稱與成本按 ABC 排列，成本數字除100。只可選一次檢測，或 S 停止免成本。可判 P 正或 N 非正，錯損失1，對0，另可 D 暫緩固定損失0.25。最小化預期損失加檢測成本。策略碼如 APD 指查 A，陽性判 P，陰性判 D，停止如 SNN 需重複同一判斷。提供一項以原文為據的競爭解釋，及可實作查證，需有固定條件、比較方向與可推翻的判準，針對這家公司而非僅重述策略。"""
WRITE = (
    COMMON
    + """aux 全零即無輔助，否則每項按 ABC 列出四個量，依序為陽性且正貢獻、陽性且非正、陰性且正、陰性且非正的聯合權重，均放大四倍。可能有誤，獨立檢查。不提組別或提示。依序交一個 JSON 陣列，每列 [id,策略碼,競爭解釋,查證]，兩段各不超過 52 個繁體中文字，每列壓縮不超過 156 o200k_base tokens。"""
)
JUDGE = (
    COMMON
    + """兩份匿名作答均為 [策略碼,競爭解釋,查證]。只評兩個文字欄，策略碼另外精算。每份各給四個獨立 0/1 整數分。①精確引用數值或具體業務及其變化方向。②指出競爭解釋且不混淆口徑、時間、相關與因果。③具體可執行的同口徑對照，說清控制項和可觀測量。④明確說出哪種結果推翻哪個解釋且邏輯成立，僅說哪項更可能或重述原文不給分。缺答全零。僅交一個 JSON 物件，每個題號映至 [[第一份四分],[第二份四分]]，勿遺漏。"""
)


def policies(ws, costs):
    """Enumerate all 30 policies directly in integer cost units."""
    loss = {}
    for j, k in enumerate("ABCS"):
        for a, b in product("PND", repeat=2):
            if k == "S" and a != b:
                continue
            value = 0
            for w, f, g, x, *p in ws:
                chance = p[j] if k != "S" else 4
                penalty = {"D": 25, "P": 100 * int(x <= 0), "N": 100 * int(x > 0)}
                value += (
                    w
                    * f
                    * g
                    * (
                        chance * penalty[a]
                        + (4 - chance) * penalty[b]
                        + (0 if k == "S" else 4 * costs[j])
                    )
                )
            loss[k + a + b] = value
    return loss


def sample(i):
    rng = Random(67423 + i)
    for _ in range(1000):
        signs = [-1, 1] * 3
        rng.shuffle(signs)
        ws = [
            [
                rng.randint(1, 5),
                rng.randint(1, 3),
                rng.randint(1, 3),
                s * rng.randint(1, 9),
                *[rng.randint(0, 4) for _ in range(3)],
            ]
            for s in signs
        ]
        costs = [rng.randint(1, 7) for _ in range(3)]
        table = policies(ws, costs)
        best, second = sorted(table, key=table.get)[:2]
        if table[best] == table[second] or not any(
            min((v for k, v in table.items() if k[0] == a and k[1] != k[2]))
            < min(v for k, v in table.items() if k[0] == a and k[1] == k[2])
            for a in "ABC"
        ):
            continue
        weights = [w * f * g for w, f, g, *_ in ws]
        plan = value_of_evidence(
            weights,
            [r[3] for r in ws],
            {
                a: {"cost": costs[j] / 100, "prob": [r[j + 4] / 4 for r in ws]}
                for j, a in enumerate("ABC")
            },
        )
        aux = []
        for opt in plan["options"].values():
            aux.append(
                [
                    f"{int(4 * opt[s][k]):03d}"
                    for s in ("yes", "no")
                    for k in ("positive", "nonpositive")
                ]
            )
        q = plan["query"]
        code = (
            q + "".join(plan["options"][q][s]["action"] for s in ("yes", "no"))
            if q
            else "S" + plan["stop"]["action"] * 2
        )
        if (
            code != best
            or abs(plan["expected_loss"] - table[best] / (400 * sum(weights))) > 1e-9
        ):
            raise ValueError("inconsistent solver")
        return (
            ws,
            costs,
            aux,
            best,
            {k: v / (400 * sum(weights)) for k, v in table.items()},
        )
    raise ValueError("no valid decision")


def cases(root):
    docs = read(root / "docs3.json")
    ids = [a["cik"] for a in read(root / "audit.json") if a["cik"] in docs]
    result = {}
    for i, line in enumerate((root / "axes.txt").read_text().splitlines(), 1):
        n, text = line.split(" ", 1)
        channel, *tests = text.split("|")
        c = ids[int(n) - 1]
        quote = docs[c]["sources"]["report"]["attribution"][0]["quote"]
        ws, costs, aux, best, table = sample(i)
        k = f"V{i:02}"
        result[k] = {
            "item": {
                "id": k,
                "quote": quote,
                "channel": channel,
                "tests": tests,
                "costs": costs,
                "W": ws,
            },
            "cik": c,
            "aux": aux,
            "best": best,
            "table": table,
        }
    if len(result) != 16 or len({r["cik"] for r in result.values()}) != 16:
        raise ValueError("wrong challenge roster")
    return result


def tasks(root, verify=False):
    items = list(cases(root).values())
    packets = []
    for arm, b in BATCHES:
        rows = [
            dict(r["item"], aux=r["aux"] if arm == "assisted" else [["000"] * 4] * 3)
            for r in items[8 * b : 8 * (b + 1)]
        ]
        packets.append(
            WRITE + "\n" + "\n".join(encode(r).decode() for r in rows) + "\n"
        )
    for i, p in enumerate(packets):
        if list(map(count, p.splitlines(True))) != list(
            map(count, packets[(i + 2) % 4].splitlines(True))
        ):
            raise ValueError("unequal budgets")
        file(root, f"extra{i}.txt", p.encode(), verify)
    return list(map(count, packets))


def answers(root):
    stats = {a: Counter() for a in ARMS}
    data = {a: {} for a in ARMS}
    items = cases(root)
    for i, (arm, b) in enumerate(BATCHES):
        rows = read(root / f"work{i}.json")
        stats[arm]["input"] += count((root / f"extra{i}.txt").read_text())
        stats[arm]["output"] += count(encode(rows).decode())
        for k in list(items)[8 * b : 8 * (b + 1)]:
            found = (
                [v for v in rows if isinstance(v, list) and v and v[0] == k]
                if isinstance(rows, list)
                else []
            )
            r = found[0] if len(found) == 1 else []
            ok = (
                len(r) == 4
                and isinstance(r[1], str)
                and r[1] in items[k]["table"]
                and all(isinstance(s, str) and 0 < len(s) <= 52 for s in r[2:])
                and count(encode(r).decode()) <= 156
            )
            stats[arm]["valid"] += int(ok)
            data[arm][k] = r[1:] if ok else None
    return data, stats


def review(root, j):
    data, _ = answers(root)
    entries = {
        k: (v["item"], {a: data[a][k] for a in ARMS}) for k, v in cases(root).items()
    }
    docs = read(root / "docs3.json")
    ids = [a["cik"] for a in read(root / "audit.json") if a["cik"] in docs]
    for i, idx in enumerate((32, 33), 17):
        quote = docs[ids[idx - 1]]["sources"]["report"]["attribution"][0]["quote"]
        ws, costs, _, best, _ = sample(i)
        if idx == 32:
            good = [
                best,
                "營收增量含匯率正貢獻3740萬及有機增長，不能全歸匯差。",
                "固定匯率及合併範圍重算同比增量，若仍為正則否定純匯率解釋。",
            ]
            bad = [best, "匯率負貢獻抵銷全部有機成長。", "追蹤下期總營收。"]
            channel = "匯率"
        else:
            good = [
                best,
                "退稅及組合均有利，銷量反而減少，增量未必靠組合。",
                "同品項成本固定並剔除退稅，若換回舊組合反而更高則否定組合改善。",
            ]
            bad = [best, "銷量成長帶動關稅調升。", "多找相關證據。"]
            channel = "組合"
        entries[f"V{i}"] = (
            {
                "quote": quote,
                "W": ws,
                "costs": costs,
                "tests": ["當期金額", "固定權重金額", "可比數量"],
                "channel": channel,
            },
            {"good": good, "bad": bad},
        )
    ids = list(entries)
    sides = [0, 1] * 8
    Random(6446).shuffle(sides)
    positions = dict(zip(ids, sides + [0, 1], strict=True))
    Random(6907 + j).shuffle(ids)
    rows = []
    key = {}
    for i, k in enumerate(ids, 1):
        entry, pair = entries[k]
        order = list(pair)
        if positions[k] != j:
            order.reverse()
        label = f"Q{i:02}"
        rows.append(
            encode(dict(entry, id=label, submissions=[pair[a] for a in order])).decode()
        )
        key[label] = (k, order)
    return JUDGE + "\n" + "\n".join(rows) + "\n", key


def reviews(root, verify=False):
    tasks(root, True)
    counts = []
    for j in range(2):
        prompt, _ = review(root, j)
        file(root, f"panel{j}.txt", prompt.encode(), verify)
        counts.append(count(prompt))
    return counts


def score(root):
    from .blind import collect

    counts = reviews(root, True)
    data, stats = answers(root)
    votes, controls = collect(root, "marks", data, lambda j: review(root, j)[1])
    out = {"judge_tokens": counts, "budgets": stats, "controls": controls}
    rows = []
    for k, d in cases(root).items():
        row = {"id": k, "cik": d["cik"], "case": d["item"], "best": d["best"]}
        table = d["table"]
        for a in ARMS:
            response = data[a][k]
            choice = response[0] if response else "?"
            ratings = [v[a] for v in votes[k]]
            row[a] = {
                "answer": response,
                "policy": int(choice == d["best"]),
                "query": int(choice[0] == d["best"][0]),
                "regret": table.get(choice, max(table.values())) - min(table.values()),
                "ratings": ratings,
                "marks": sum(map(sum, ratings)),
            }
        rows.append(row)
    for a in ARMS:
        out[a] = {
            "n": len(rows),
            "optimal": sum(r[a]["policy"] for r in rows),
            "query": sum(r[a]["query"] for r in rows),
            "mean_regret": mean(r[a]["regret"] for r in rows),
            "votes": totals([v for r in rows for v in r[a]["ratings"]]),
        }
    for field in ("policy", "query", "marks", "regret"):
        out[field] = effect(
            [
                (r["assisted"][field] - r["direct"][field])
                * (-1 if field == "regret" else 1)
                for r in rows
            ]
        )
    return out, rows
