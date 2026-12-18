"""Freeze the shared first drafts, retry prompts and masked assessment contract."""

from pathlib import Path

from research.hypogen2.adaptive.design import RUBRIC, emit
from research.hypogen2.focus.design import LIMITS, PROMPTS
from research.hypogen2.p4.design import (
    compact,
    digest,
    read,
    require,
    shuffle,
    tokens,
    write,
)

HERE = Path(__file__).resolve().parent
IDS = [f"{pair:02}{side}" for pair in range(1, 61) for side in "ab"]
FIRST = "first"
ARMS = (FIRST, *PROMPTS)


def packets():
    events = read(HERE / "events.json")
    require(
        [e["id"] for e in events] == IDS
        and all(
            set(e) == {"id", "issuer", "period", "event"} and all(e.values())
            for e in events
        ),
        "events",
    )
    require(len({r["event"] for r in events}) == 120, "duplicate")
    require(len({r["issuer"] for r in events}) == 60, "companies")
    index = {k: f"T{i:03}" for i, k in enumerate(shuffle(IDS, "retries"), 1)}
    sheets = {f"w{i}": [] for i in range(1, 7)}
    for source in range(6):
        offsets = range(source * 10, source * 10 + 10)
        require(
            sum("Q" in events[2 * j]["period"] for j in offsets) == 5, "period balance"
        )
        for rank, x in enumerate(shuffle(list(offsets), "retry-pair")):
            pair = events[2 * x : 2 * x + 2]
            require(
                len({(r["issuer"], r["period"]) for r in pair}) == 1,
                "changed company or period",
            )
            for side, item in enumerate(shuffle(pair, "retry-side")):
                name = f"w{1 + 2 * ((rank + source) % 3) + side}"
                sheets[name].append(dict(item, id=index[item["id"]]))
    require({len(s) for s in sheets.values()} == {20}, "unbalanced")
    return {v: k for k, v in index.items()}, {
        name: shuffle(rows, "retry-first") for name, rows in sheets.items()
    }


def inputs(row, count):
    sizes = {count(prompt + "\n" + compact(row)) for prompt in PROMPTS.values()}
    require(len(sizes) == 1 and max(sizes) <= LIMITS["input"], "asymmetric input")
    return sizes.pop()


def manifest(reference_digest):
    index, sheets = packets()
    count = tokens()
    require({count(p) for p in PROMPTS.values()} == {421}, "prompt drift")
    return {
        "protocol": digest((HERE / "PROTOCOL.md").read_text()),
        "events": digest(read(HERE / "events.json")),
        "references": reference_digest,
        "prompts": digest(PROMPTS),
        "rubric": digest(RUBRIC),
        "limits": LIMITS,
        "sheets": digest(sheets),
        "inputs": {
            index[e["id"]]: inputs(e, count) for rows in sheets.values() for e in rows
        },
    }


def references(key):
    require(
        [x["id"] for x in key] == IDS
        and all(set(x) == {"id", "target", "reject"} and all(x.values()) for x in key),
        "reference",
    )
    return digest(key)


def freeze(dest, key):
    write(HERE / "lock.json", manifest(references(read(key))))
    for name, rows in packets()[1].items():
        emit(dest, name, PROMPTS["direct"], rows)
        print(name, len(rows))
