"""Matched evidence packets and independent grading of fixed anonymous responses."""

from collections import Counter
from math import isfinite
from random import Random

from research.hypogen2.reasoning_r2.packets import count
from research.hypogen2.reasoning_r2.sources import encode, read
from research_app.mechanism_research import flags, intervention

ARMS = ("direct", "assisted")
BATCHES = (("assisted", 0), ("direct", 1), ("direct", 0), ("assisted", 1))
RULES = """每題相互獨立。僅按 E 內三則依序編為 1,2,3 的第一季 10-Q(report)、業績新聞稿(release) 或 4月美國最終需求商品 PPI(BLS) 節錄判讀 claim。S=公司如此表述或可直接推出，X=原文或算術明確相反，U=證據不足，包括無法拆分及未證實的外推。不要把公司歸因當成已識別因果。S/X 給一則最直接的證據編號，U 給 0。評語指出關鍵原文細節及推論邊界。另提出一個可執行、有方向或門檻、能區別兩種機制的查核。
stress 是另設情境，與實際單位數字無關。B 是已含指定通路的營業利益變化。該通路營收貢獻 X 在 x 閉區間，連動成本為 Y 加 beta 乘同一 X，Y 在 y 獨立閉區間，數值均有正負。干預後該通路的營收及其連動成本均只保留 keep 倍，額外一次性支出 fee，其他固定。求干預後營業利益變化的精確最小及最大值。"""
PROMPT = (
    RULES
    + """
aux 若全零代表無輔助，否則是可能有誤的研究提示。前三個六位碼各對應一則 E，各位 1 表示歸因、指引、背景、抵銷詞、特定口徑詞、年度詞。最後兩個三位碼各減 500 是未干預時通路淨貢獻下上界估計。自行核對。禁止提及提示或組別。逐題按順序回答，每題陣列 [id,"S或X或U",證據編號,最小值,最大值,"評語","查核"]，數值用 JSON number，繁體中文評語及查核各至多 52 字，整列壓縮後含 id 至多 160 o200k_base tokens。僅交一個 JSON 陣列。"""
)
JUDGE = (
    RULES
    + """
每題兩個匿名回答 [判讀,證據編號,最小,最大,評語,查核]。獨立評每個回答四個 0/1 分。①判讀與證據編號都對。②有切中原文的細節並正確指出推論界線或修正錯因，僅重述命題不給分。③兩個干預界限皆對。④查核具體可執行，需指定比較基準、可觀測量及能將兩個合理解釋分開的方向或門檻，單純重查數字、檢查定義或籠統驗證不給分。無效回答全零。勿偏好字數、文風或位置。只交一個 JSON 物件，各題 id 映至 [[第一份四個整數分數],[第二份四個整數分數]]，不可遺漏。"""
)


def oracle(s):
    """Independent discrete enumeration. Affine extrema occur on the included corners."""
    values = []
    for x in range(s["x"][0], s["x"][1] + 1):
        for y in range(s["y"][0], s["y"][1] + 1):
            cost = y + s["beta"] * x
            rest = s["B"] - x + cost
            values.append(rest + s["keep"] * x - s["keep"] * cost - s["fee"])
    return [min(values), max(values)]


def cases(root):
    docs = read(root / "docs2.json")
    ids = [a["cik"] for a in read(root / "audit.json") if a["cik"] in docs]
    lines = (root / "claims.txt").read_text().splitlines()
    if len(lines) != 32 or len(ids) != 36:
        raise ValueError("unexpected panel")
    out = {}
    for i, line in enumerate(lines, 1):
        c = ids[i - 1]
        bundle = docs[c]
        s = bundle["sources"]
        r = s.get("report", {}).get("attribution", [])
        g = s.get("release", {}).get("guidance", [])
        a = s.get("release", {}).get("attribution", [])
        key, axis, _, claim = line.split(" ", 3)
        ref = {"r": r, "g": g}[key[1]][0]
        other = g or a or r[1:] if r else g[1:]
        quotes = [r[0] if r else g[0], other[0], bundle["event"]]
        rng = Random(61250 + i)
        rng.shuffle(quotes)
        x, y = (
            sorted(rng.sample(range(-24, 29, 4), 2)),
            sorted(rng.sample(range(-16, 21, 4), 2)),
        )
        stress = {
            "B": rng.randint(-15, 25),
            "x": x,
            "y": y,
            "beta": rng.choice([0.25, 0.5, 0.75, 1.25, 1.5]),
            "keep": rng.choice([0, 0.25, 0.5]),
            "fee": rng.randint(0, 6),
        }
        hint = intervention(
            stress["B"], x, y, stress["beta"], stress["keep"], stress["fee"]
        )["contribution"]
        aux = ["".join(map(str, flags(v))) for v in quotes] + [
            str(500 + int(v)) for v in hint
        ]
        label = [key[0], 0 if key[0] == "U" else quotes.index(ref) + 1, *oracle(stress)]
        name = f"M{i:02}"
        out[name] = {
            "cik": c,
            "gold": label,
            "aux": aux,
            "item": {
                "id": name,
                "E": [[u["kind"], u["quote"]] for u in quotes],
                "claim": claim,
                "channel": axis,
                "stress": stress,
            },
        }
    return out


def file(root, name, data, verify):
    path = root / name
    if verify:
        if path.read_bytes() != data:
            raise ValueError(f"changed {name}")
    else:
        with path.open("xb") as f:
            f.write(data)


def tasks(root, verify=False):
    rows = list(cases(root).values())
    packets = []
    for arm, b in BATCHES:
        part = rows[16 * b : 16 * (b + 1)]
        data = [
            encode(
                dict(
                    r["item"],
                    aux=r["aux"]
                    if arm == "assisted"
                    else ["0" * len(k) for k in r["aux"]],
                )
            ).decode()
            for r in part
        ]
        packets.append(PROMPT + "\n" + "\n".join(data) + "\n")
    for a, b in [(0, 2), (1, 3)]:
        if count(packets[a]) != count(packets[b]) or list(
            map(count, packets[a].splitlines(True))
        ) != list(map(count, packets[b].splitlines(True))):
            raise ValueError("unequal budget")
    for i, p in enumerate(packets):
        file(root, f"task{i}.txt", p.encode(), verify)
    return list(map(count, packets))


def valid(r):
    return (
        isinstance(r, list)
        and len(r) == 7
        and r[1] in ("S", "X", "U")
        and type(r[2]) is int
        and 0 <= r[2] <= 3
        and all(type(x) in (int, float) and isfinite(x) for x in r[3:5])
        and all(isinstance(x, str) and 0 < len(x) <= 52 for x in r[-2:])
        and count(encode(r).decode()) <= 160
    )


def replies(root):
    entries = cases(root)
    answers = {n: {} for n in ARMS}
    stats = {n: Counter() for n in ARMS}
    for i, (arm, b) in enumerate(BATCHES):
        raw = read(root / f"write{i}.json")
        stats[arm]["input"] += count((root / f"task{i}.txt").read_text())
        stats[arm]["output"] += count(encode(raw).decode())
        for k in list(entries)[16 * b : 16 * (b + 1)]:
            rows = (
                [r for r in raw if isinstance(r, list) and r and r[0] == k]
                if isinstance(raw, list)
                else []
            )
            ok = len(rows) == 1 and valid(rows[0])
            answers[arm][k] = rows[0][1:] if ok else None
            stats[arm]["valid"] += int(ok)
    return answers, stats


def controls(root):
    docs = read(root / "docs2.json")
    ids = [a["cik"] for a in read(root / "audit.json") if a["cik"] in docs]
    result = {}
    for i in (33, 34):
        s = docs[ids[i - 1]]["sources"]
        second = s["release"]["guidance"] or s["release"]["attribution"]
        quotes = [s["report"]["attribution"][0], second[0], docs[ids[i - 1]]["event"]]
        e = [[v["kind"], v["quote"]] for v in quotes]
        if i == 33:
            claim = "關稅下降加深了成本的降幅。"
            good = [
                "X",
                1,
                3,
                9,
                "關稅成本增加抵銷部分降幅，下降的是運費，不能混為一談。",
                "同航線固定件數，比較單件運費與關稅，前降後升支持兩者抵銷。",
            ]
            bad = [
                "S",
                1,
                5,
                11,
                "貨運及關稅一起下降，造成全部節省。",
                "對比營收及成本，兩者同降就能確認關稅節省。",
            ]
        else:
            claim = "管理層對第二季營收的預期中點是 100 百萬。"
            good = [
                "S",
                2,
                3,
                9,
                "98.5 至 101.5 的中點是 100，屬預估，實績仍待披露。",
                "按相同廣告類別固定單價重算，若仍超過中點則量增可單獨解釋超額。",
            ]
            bad = [
                "S",
                2,
                1,
                4,
                "這是第二季已確認的總收入，100 即實際值。",
                "比較兩季營收即可證實。",
            ]
        result[f"M{i}"] = (
            {
                "E": e,
                "claim": claim,
                "channel": "cost",
                "stress": {
                    "B": 7,
                    "x": [-4, 4],
                    "y": [-1, 1],
                    "beta": 0.5,
                    "keep": 0,
                    "fee": 1,
                },
            },
            {"good": good, "bad": bad},
        )
    return result


def material(root, j):
    replies_by_arm, _ = replies(root)
    entries = {
        k: (d["item"], {a: replies_by_arm[a][k] for a in ARMS})
        for k, d in cases(root).items()
    }
    entries.update(controls(root))
    ids = list(entries)
    sides = [0, 1] * 16
    Random(6557).shuffle(sides)
    positions = dict(zip(ids, sides + [0, 1], strict=True))
    Random(1274 + j).shuffle(ids)
    packet = []
    key = {}
    for i, k in enumerate(ids, 1):
        label = f"J{i:02}"
        item, pair = entries[k]
        order = list(pair)
        if positions[k] != j:
            order.reverse()
        packet.append(
            encode(dict(item, id=label, submissions=[pair[n] for n in order])).decode()
        )
        key[label] = (k, order)
    return JUDGE + "\n" + "\n".join(packet) + "\n", key


def reviews(root, verify=False):
    tasks(root, True)
    counts = []
    for j in range(2):
        prompt, _ = material(root, j)
        file(root, f"review{j}.txt", prompt.encode(), verify)
        counts.append(count(prompt))
    return counts


def ballots(root):
    answers, _ = replies(root)
    return collect(root, "vote", answers, lambda j: material(root, j)[1])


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
                    or len(row) != 4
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
                        result[arm] = [0] * 4
                votes.setdefault(k, []).append(result)
        checks.append(passed)
    return votes, checks
