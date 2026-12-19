"""Prepare differently shuffled blind copies. Never include method or reference labels."""

from research_app.earnings import EarningsError

from .design import (
    HERE,
    digest,
    live,
    lock,
    original,
    packets,
    play,
    read,
    repair,
    require,
    trials,
    write,
)


def parse(t, f):
    inputs = {
        x.symbol: live.math.Input(**x.model_dump(), quote=x.label, kind="row")
        for x in t.p.fields
    }
    tree = live.math.parse(f, inputs)
    if tree.unit != live.math.dimension("元") or any(
        x.op in ("/", "MEAN") for x in tree.walk()
    ):
        raise EarningsError("unsupported formula")
    return tree


def normalize(t, f):
    try:
        return parse(t, f).render()
    except EarningsError:
        return f


def blind(answers):
    books, selected = packets()
    require(
        lock(books, selected) == read(HERE / "first_lock.json"), "first packets drift"
    )
    require(set(books) == set(answers), "role")
    for role, book in books.items():
        require(set(answers[role]) == set(book), "incomplete " + role)
    unique = {}
    sources = {}
    for i, (q, t) in enumerate(trials().items()):
        if not selected[q]["conflict"]:
            continue
        w = t.ids.index(selected[q]["slot"])
        report, body, _, _ = play(t, w)
        local = [
            x["formula"] for x in repair.inspect(report, body)["suggestions"].values()
        ]
        free = answers[f"free{i % 2}"][q]
        item = {"event": t.c["event"], "fields": t.c["fields"]}
        for arm, raw in (("local", local), ("free", free)):
            require(
                isinstance(raw, list)
                and len(raw) <= 2
                and all(isinstance(x, str) for x in raw),
                "format",
            )
            for pos, f in enumerate(raw):
                canonical = normalize(t, f)
                uid = digest([q, canonical])
                unique[uid] = item | {"formula": canonical}
                sources[f"{q}/{arm}/{pos}"] = uid
        if i < 2:
            unique[f"control{i}"] = item | {"formula": ("SUM(F)", "SUM(A-A)-SUM(A)")[i]}
    packets_out = {}
    maps = {}
    for j in (0, 1):
        role = f"vote{j}"
        maps[role] = {
            f"V{i:02}": key
            for i, key in enumerate(original.permute(sorted(unique), role), 1)
        }
        packets_out[role] = {tag: unique[key] for tag, key in maps[role].items()}
    stamp = {
        "outputs": digest(answers),
        "methods": digest(sources),
        "maps": digest(maps),
        "books": {k: digest(b) for k, b in packets_out.items()},
    }
    return packets_out, maps, sources, stamp


if __name__ == "__main__":
    import sys
    from pathlib import Path

    src = Path(sys.argv[1])
    ans = {
        role: read(src / (role + "_out.json"))
        for role in ("calc0", "calc1", "free0", "free1")
    }
    issued, _, _, stamp = blind(ans)
    write(HERE / "answers.json", ans)
    write(HERE / "review_lock.json", stamp)
    for role, items in issued.items():
        write(src / (role + ".json"), items)
        print(role, len(items))
