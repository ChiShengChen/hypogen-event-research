"""Make balanced production-prompt packets before either arm sees the labels."""

from pathlib import Path

from research.hypogen2.adaptive.design import DIRECT, RUBRIC, emit
from research.hypogen2.p4.design import (
    compact,
    digest,
    read,
    require,
    shuffle,
    tokens,
    write,
)
from research_app.economic_focus import PROMPT

HERE = Path(__file__).resolve().parent
PROMPTS = {"direct": DIRECT, "focus": PROMPT}
LIMITS = {"input": 950, "output": 650}
WRITERS = {
    f"w{i + 1:02}": (arm, fold)
    for i, (fold, arm) in enumerate((k, a) for k in range(6) for a in PROMPTS)
}


def packets():
    events = read(HERE / "events.json")
    ids = [f"{i:02}{s}" for i in range(1, 51) for s in "ab"]
    require(
        [e["id"] for e in events] == ids
        and all(
            set(e) == {"id", "event", "issuer", "period"} and all(e.values())
            for e in events
        ),
        "events",
    )
    require(len({e["event"] for e in events}) == len(ids), "duplicate event")
    labels = {k: f"E{i:03}" for i, k in enumerate(shuffle(ids, "focus-e"), 1)}
    batches = [[] for _ in range(6)]
    for n, x in enumerate(shuffle(list(range(50)), "focus-pairs")):
        pair = events[2 * x : 2 * x + 2]
        require(len({(r["issuer"], r["period"]) for r in pair}) == 1, "pair")
        for side, item in enumerate(shuffle(pair, f"focus-side-{x}")):
            batches[2 * (n % 3) + side].append(dict(item, id=labels[item["id"]]))
    return {v: k for k, v in labels.items()}, {
        w: shuffle(batches[fold], f"focus-sheet-{fold}") for w, (_, fold) in WRITERS.items()
    }


def manifest(key):
    index, sheets = packets()
    require(
        [x["id"] for x in key] == sorted(index.values())
        and all(set(x) == {"id", "target", "reject"} and all(x.values()) for x in key),
        "reference",
    )
    count = tokens()
    sizes = {name: count(p) for name, p in PROMPTS.items()}
    require(set(sizes.values()) == {421}, "instructions")
    inputs = {
        name: [count(PROMPTS[WRITERS[name][0]] + "\n" + compact(row)) for row in rows]
        for name, rows in sheets.items()
    }
    require(max(map(max, inputs.values())) <= LIMITS["input"], "length")
    require(
        all(inputs[f"w{i:02}"] == inputs[f"w{i + 1:02}"] for i in range(1, 13, 2)),
        "equal prompt lengths",
    )
    return {
        "protocol": digest((HERE / "PROTOCOL.md").read_text()),
        "events": digest(read(HERE / "events.json")),
        "key": digest(key),
        "packets": digest(sheets),
        "rubric": digest(RUBRIC),
        "assignment": WRITERS,
        "prompts": digest(PROMPTS),
        "sizes": sizes,
        "inputs": inputs,
        "limits": LIMITS,
    }


def freeze(dest, key):
    write(HERE / "lock.json", manifest(read(key)))
    for name, rows in packets()[1].items():
        emit(dest, name, PROMPTS[WRITERS[name][0]], rows)
        print(name, len(rows))
