"""Pre-generation lock. All trial files are ordinary UTF-8 JSON, no model calls."""

from pathlib import Path

from research.hypogen2.p4.design import (
    RUBRIC,
    compact,
    digest,
    read,
    require,
    shuffle,
    tokens,
    write,
)
from research_app.unified_pool import COMPARE, ROUTES

HERE = Path(__file__).resolve().parent
WRITERS = {
    f"w{i + 1}": (arm, i % 2)
    for i, arm in enumerate(arm for arm in ROUTES for _ in range(2))
}
LIMITS = {"input": 800, "output": 600, "choose_input": 2200, "choose_output": 240}


def packets():
    events = read(HERE / "events.json")
    ids = [f"{i:02}{side}" for i in range(1, 9) for side in "ab"]
    require(
        [x["id"] for x in events] == ids
        and all(set(x) == {"id", "event", "issuer", "period"} for x in events),
        "events",
    )
    require(len({x["event"] for x in events}) == 16, "unique events")
    aliases = {k: f"E{i:02}" for i, k in enumerate(shuffle(ids, "unified-alias"), 1)}
    folds = [[], []]
    for i in range(0, 16, 2):
        pair = events[i : i + 2]
        require(len({(x["issuer"], x["period"]) for x in pair}) == 1, "pair")
        for f, x in enumerate(shuffle(pair, "unified-fold")):
            folds[f].append(dict(x, id=aliases[x["id"]]))
    return aliases, {
        name: shuffle(folds[fold], "unified-order")
        for name, (_, fold) in WRITERS.items()
    }


def manifest(key):
    aliases, bundles = packets()
    require(
        [x["id"] for x in key] == sorted(aliases)
        and all(
            set(x) == {"id", "target", "accept", "reject", "why"} and all(x.values())
            for x in key
        ),
        "reference",
    )
    count = tokens()
    sizes = {a: count(p) for a, p in ROUTES.items()}
    require(set(sizes.values()) == {421}, "instruction length")
    costs = {
        name: [count(ROUTES[arm] + "\n" + compact(row)) for row in bundles[name]]
        for name, (arm, _) in WRITERS.items()
    }
    require(max(map(max, costs.values())) <= LIMITS["input"], "input cap")
    return {
        "protocol": digest((HERE / "PROTOCOL.md").read_text()),
        "events": digest(read(HERE / "events.json")),
        "reference": digest(key),
        "writers": WRITERS,
        "packets": digest(bundles),
        "prompts": digest(ROUTES),
        "choice": digest(COMPARE),
        "rubric": digest(RUBRIC),
        "limits": LIMITS,
        "inputs": costs,
    }


def freeze(key, dest):
    lock = manifest(read(key))
    write(HERE / "design_lock.json", lock)
    for name, rows in packets()[1].items():
        (Path(dest) / f"{name}.txt").write_text(
            ROUTES[WRITERS[name][0]] + "\n" + "\n".join(map(compact, rows)) + "\n"
        )
