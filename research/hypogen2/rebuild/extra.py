"""Post-hoc free-form completions on exactly those conflicts left out of round one."""

from collections import Counter

from . import score
from .design import HERE, digest, read, require, trials, write
from .supplement import books, stamp


def run(raw):
    packets, keys = books()
    require(stamp(packets, keys) == read(HERE / "extra_lock.json"), "supplement drift")
    extra = {}
    require(len(raw) == len(packets), "groups")
    for a, b in zip(raw, packets, strict=True):
        require(
            set(a) == set(b) and len(b) == len({keys[k][0] for k in b}), "assignment"
        )
        extra.update({tuple(keys[tag]): v for tag, v in a.items()})
    initial = read(HERE / "answers.json")
    slots = read(HERE / "first_lock.json")["selected"]
    events = read(HERE / "results.json")["events"]
    records = {}
    counts = Counter()
    for n, (q, t) in enumerate(trials().items()):
        grid = score.bills(q, t)
        for w, row in events[q].items():
            if row["status"] != "conflict":
                continue
            first = slots[q]["slot"] == w
            forms = initial[f"free{n % 2}"][q] if first else extra[q, w]
            require(
                isinstance(forms, list)
                and len(forms) <= 2
                and all(isinstance(x, str) for x in forms),
                "bad proposal",
            )
            test = score.compare(t, t.ids.index(w), row["log"], grid)
            flags = [test(f) for f in forms]
            hit = any(a["hit"] for a in flags)
            fallback = not row["local"]
            key = "first" if first else "extra"
            counts[key] += 1
            counts[key + "_hit"] += hit
            counts["all_free"] += hit
            counts["all_local"] += row["hit"]
            counts["selective"] += hit if fallback else row["hit"]
            counts["fallback_calls"] += fallback
            counts["offered"] += len(forms)
            counts["fit"] += sum(a["fit"] for a in flags)
            records[q + "/" + w] = {
                "first": first,
                "fallback": fallback,
                "hit": hit,
                "local": row["hit"],
                "scores": flags,
            }
    require(
        len(records) == len(extra) + sum(v["conflict"] for v in slots.values()),
        "missing case",
    )
    return {"answers_digest": digest(raw), "counts": dict(counts), "cases": records}


if __name__ == "__main__":
    import sys
    from pathlib import Path

    if len(sys.argv) > 1:
        raw = [read(Path(sys.argv[1]) / f"add{i}_out.json") for i in range(3)]
        result = run(raw)
        write(HERE / "extra_answers.json", raw)
        write(HERE / "extra_results.json", result)
    else:
        result = run(read(HERE / "extra_answers.json"))
        require(result == read(HERE / "extra_results.json"), "additional results drift")
    print(result["counts"])
