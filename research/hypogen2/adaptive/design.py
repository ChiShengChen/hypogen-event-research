"""Lock the shared draft, blind events, reference digest and independent rubric."""

from pathlib import Path

from research.hypogen2.p4.design import (
    compact,
    digest,
    read,
    require,
    shuffle,
    tokens,
    write,
)
from research_app.unified_pool import ROUTES

HERE = Path(__file__).resolve().parent
DIRECT = ROUTES["direct"]
RUBRIC = """獨立審核每題，原文是虛構事件，target 和 reject 是事前參考條件。只判主指標，不代填遺漏的條件。
fit=1 表示指標直接量到關鍵經濟環節，適用母體、時段、分母及基準與題意相符。接受經濟等價的代理與明確可拆出的分解項。期間與公司可沿用題面。總量或相關現象不能替代指定環節。
test=1 表示兩種不同原因能在同一可重算、有來源及基準的差額上導出相反正負號，事件沒有排除任一原因。可用具體內部資料。循環定義、需另查指標裁決、漏必要分母或無法重算均不通過。兩項分開評。
每列只有 id、fit、test、reason，兩分數各為整數 0 或 1。reason 以簡短繁中具體說明。"""
LIMITS = {"direct": 900, "follow": 1600, "output": 650}


def packets():
    events = read(HERE / "events.json")
    ids = [f"{i:02}{side}" for i in range(1, 51) for side in "ab"]
    require(
        [e["id"] for e in events] == ids
        and all(
            set(e) == {"id", "issuer", "period", "event"} and all(e.values())
            for e in events
        ),
        "events",
    )
    require(len({e["event"] for e in events}) == 100, "duplicate")
    labels = {k: f"E{i:03}" for i, k in enumerate(shuffle(ids, "ad-label"), 1)}
    sheets = {f"w{i}": [] for i in range(1, 7)}
    pairs = shuffle(list(range(50)), "ad-pairs")
    for rank, x in enumerate(pairs):
        pair = events[2 * x : 2 * x + 2]
        require(len({(r["issuer"], r["period"]) for r in pair}) == 1, "pair")
        for side, e in enumerate(shuffle(pair, "ad-side")):
            sheets[f"w{1 + rank % 3 + 3 * side}"].append(dict(e, id=labels[e["id"]]))
    return {v: k for k, v in labels.items()}, {
        name: shuffle(sheet, "ad-order") for name, sheet in sheets.items()
    }


def manifest(key):
    index, sheets = packets()
    require(
        [r["id"] for r in key] == sorted(index.values())
        and all(set(r) == {"id", "target", "reject"} and all(r.values()) for r in key),
        "reference",
    )
    count = tokens()
    inputs = {
        k: [count(DIRECT + "\n" + compact(x)) for x in sheet]
        for k, sheet in sheets.items()
    }
    require(max(map(max, inputs.values())) <= LIMITS["direct"], "overlong")
    return {
        "protocol": digest((HERE / "PROTOCOL.md").read_text()),
        "events": digest(read(HERE / "events.json")),
        "reference": digest(key),
        "sheets": digest(sheets),
        "direct": digest(DIRECT),
        "rubric": digest(RUBRIC),
        "limits": LIMITS,
        "inputs": inputs,
    }


def emit(dest, name, prompt, data):
    (Path(dest) / (name + ".txt")).write_text(
        prompt + "\n" + "\n".join(map(compact, data)) + "\n"
    )


def freeze(dest, key):
    lock = manifest(read(key))
    write(HERE / "design_lock.json", lock)
    for name, sheet in packets()[1].items():
        emit(dest, name, DIRECT, sheet)
        print(name, len(sheet))
