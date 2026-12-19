"""Post-hoc completion of free proposals on the remaining contradictions."""

from .design import HERE, digest, read, trials, write


def books():
    events = read(HERE / "results.json")["events"]
    selected = read(HERE / "first_lock.json")["selected"]
    out = [{} for _ in range(3)]
    mapping = {}
    for q, t in trials().items():
        slots = [
            w
            for w, x in events[q].items()
            if x["status"] == "conflict" and w != selected[q]["slot"]
        ]
        for w, i in zip(slots, sorted(range(3), key=lambda i: len(out[i]))):
            code = f"B{len(mapping) + 1:02}"
            out[i][code] = {
                "event": t.c["event"],
                "fields": t.c["fields"],
                "visible": [
                    r.formula for k, r in zip(t.ids, t.p.rules, strict=True) if k != w
                ],
                "observations": events[q][w]["log"],
            }
            mapping[code] = [q, w]
    return out, mapping


def stamp(out, mapping):
    return {
        "books": [digest(x) for x in out],
        "map": digest(mapping),
        "primary": digest(read(HERE / "results.json")),
    }


if __name__ == "__main__":
    import sys
    from pathlib import Path

    folder = Path(sys.argv[1])
    out, mapping = books()
    write(HERE / "extra_lock.json", stamp(out, mapping))
    for i, book in enumerate(out):
        write(folder / f"add{i}.json", book)
        print(i, len(book))
