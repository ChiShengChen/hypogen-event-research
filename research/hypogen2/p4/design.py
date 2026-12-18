"""Independent generation packets. No reference keys or candidate menus in the payload."""

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from research_app import mechanism_discovery as method

HERE = Path(__file__).resolve().parent
ARMS = ("direct", "switch")
PROMPTS = {"direct": method.COMMON + "\n" + method.DIRECT, "switch": method.PROMPT}
WRITERS = {
    "w1": ("direct", 0),
    "w2": ("direct", 1),
    "w3": ("switch", 0),
    "w4": ("switch", 1),
}
JUDGES = ("u", "v")
INPUT, OUTPUT = 760, 600
RUBRIC = """請以繁體中文獨立評讀每份提案。原文是虛構事件。target、accept、reject、why 為事先訂好的查證準則。各案單獨評分，不自行補條件或替換主指標。
fit 為 1 須主指標直接量到指定環節，範圍、變化及計算方式和參考條件一致，接受經濟等價的合理代理，但不得以相關總量、另一環節或原文已知事實替代。期間與公司可沿用題面。不要因用詞差異而拒絕。
test 為 1 須有不同經濟原因，推導同一可重做且有來源的有號差額在相同口徑下分別大於零和小於零。可使用具體內部紀錄。僅改名、循環定義、缺少必要分母或基準、須回頭查第二項才能判決或與事件相矛盾均為 0。與 fit 獨立打分。棄答兩項都給 0。
依序回傳 JSON 陣列，每列只有 id、fit、test、reason。分數只用整數 0 或 1，reason 用約十五到三十字說明最關鍵的判斷。"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def write(path, value):
    with Path(path).open("x", encoding="utf8") as out:
        json.dump(value, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write("\n")


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(value):
    return sha256(compact(value).encode()).hexdigest()


def shuffle(items, label):
    return sorted(items, key=lambda x: digest(["p4-change-v1", label, x]))


def packets():
    items = read(HERE / "events.json")
    fields = {"id", "issuer", "period", "event"}
    require(
        len(items) == 24 and all(set(x) == fields and all(x.values()) for x in items),
        "event projection",
    )
    index = {x["id"]: x for x in items}
    ids = [f"{i:02}{k}" for i in range(1, 13) for k in "ab"]
    require(
        set(index) == set(ids) and len({x["event"] for x in items}) == 24,
        "paired events",
    )
    sides = [[], []]
    aliases = {}
    for i in range(1, 13):
        pair = shuffle([f"{i:02}a", f"{i:02}b"], "side")
        require(
            len({(index[x]["issuer"], index[x]["period"]) for x in pair}) == 1,
            "different pair context",
        )
        for side, key in enumerate(pair):
            alias = f"E{shuffle(ids, 'case').index(key) + 1:02}"
            aliases[alias] = key
            sides[side].append(
                {
                    "id": alias,
                    **{k: index[key][k] for k in ("issuer", "period", "event")},
                }
            )
    return aliases, {
        w: shuffle(sides[side], "order") for w, (_, side) in WRITERS.items()
    }


def tokens():
    import tiktoken

    enc = tiktoken.get_encoding("o200k_base")
    return lambda s: len(enc.encode(s, disallowed_special=()))


def references(path):
    data = read(path)
    keys = {"id", "target", "accept", "reject", "why"}
    require(
        len(data) == 24 and all(set(x) == keys and all(x.values()) for x in data),
        "reference rows",
    )
    require(
        Counter(r["id"] for r in data) == Counter(packets()[0].values()),
        "reference IDs",
    )
    return {x["id"]: x for x in data}


def manifest(key):
    aliases, bundles = packets()
    count = tokens()
    sizes = {a: count(p) for a, p in PROMPTS.items()}
    require(len(set(sizes.values())) == 1, "different instruction length")
    costs = {
        w: [count(PROMPTS[WRITERS[w][0]] + "\n" + compact(row)) for row in rows]
        for w, rows in bundles.items()
    }
    require(
        costs["w1"] == costs["w3"]
        and costs["w2"] == costs["w4"]
        and max(max(x) for x in costs.values()) <= INPUT,
        "unequal exposure",
    )
    return {
        "events": digest(read(HERE / "events.json")),
        "reference": digest(references(key)),
        "arms": WRITERS,
        "aliases": aliases,
        "input_limit": INPUT,
        "output_limit": OUTPUT,
        "rubric": digest(RUBRIC),
        "prompts": {k: digest(v) for k, v in PROMPTS.items()},
        "prompt_tokens": sizes,
        "input_tokens": costs,
        "packets": {k: digest(v) for k, v in bundles.items()},
    }


def export(folder, key):
    folder.mkdir(exist_ok=True)
    write(HERE / "design_lock.json", manifest(key))
    for writer, rows in packets()[1].items():
        prompt = PROMPTS[WRITERS[writer][0]]
        (folder / f"{writer}.txt").write_text(
            prompt + "\n" + "\n".join(map(compact, rows)) + "\n", encoding="utf8"
        )
