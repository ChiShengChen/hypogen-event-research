"""Post hoc specificity probe. Changing one business rule need not invalidate a proposal."""

from collections import Counter

from research.hypogen2.adaptive.audit import read_answers
from research.hypogen2.p4.design import digest, read, require, shuffle, write

from .audit import initial
from .design import FIRST, HERE, emit
from .open_review import RULES


def packets():
    record, _, _, cases = initial()
    require(record == read(HERE / "retry_lock.json"), "draft drift")
    pairs = {}
    for i in range(1, 61):
        keys = [f"{i:02}{s}" for s in "ab"]
        if not all(cases[k]["rows"][FIRST]["view"] for k in keys):
            continue
        original, sibling = shuffle(keys, "rtr-sensitivity-choice")
        proposal = dict(cases[original]["rows"][FIRST]["view"])
        del proposal["clue"]  # Neither arm may rely on spotting a mismatched quotation.
        pairs[original] = {
            "same": cases[original]["event"],
            "other": cases[sibling]["event"],
            "proposal": proposal,
        }
    sheets, order = {}, {}
    for panel in ("m", "n"):
        for offset in (0, 1):
            name = panel + str(offset + 1)
            ids = shuffle(sorted(pairs), "rtr-sensitivity-side-" + panel)
            labels = [
                (k, ("same", "other")[(j + offset) % 2]) for j, k in enumerate(ids)
            ]
            order[name] = shuffle(labels, "rtr-sensitivity-order-" + name)
            sheets[name] = [
                {"id": f"Z{i:03}", **pairs[k][side], "proposal": pairs[k]["proposal"]}
                for i, (k, side) in enumerate(order[name], 1)
            ]
    return (
        {"rules": digest(RULES), "order": digest(order), "sheets": digest(sheets)},
        sheets,
        order,
    )


def prepare(dest):
    lock, sheets, _ = packets()
    write(HERE / "specificity_lock.json", lock)
    for name, sheet in sheets.items():
        emit(dest, name, RULES, sheet)
        print(name, len(sheet))


def evaluate():
    lock, sheets, order = packets()
    require(lock == read(HERE / "specificity_lock.json"), "probe drift")
    votes = {}
    for name, sheet in sheets.items():
        rows = read_answers(HERE / f"{name}.json", sheet, ("useful", "test", "reason"))
        for (k, side), r in zip(order[name], rows, strict=True):
            require(
                all(type(r[f]) is int and r[f] in (0, 1) for f in ("useful", "test"))
                and r["reason"].strip(),
                "vote",
            )
            votes.setdefault(k, {}).setdefault(side, {})[name[0]] = dict(r, sheet=name)
    totals = Counter()
    for pair in votes.values():
        require(
            set(pair) == {"same", "other"}
            and all(set(v) == {"m", "n"} for v in pair.values()),
            "missing ballot",
        )
        passed = {
            s: all(v["useful"] and v["test"] for v in rows.values())
            for s, rows in pair.items()
        }
        label = (
            ("both" if passed["other"] else "same_only")
            if passed["same"]
            else ("other_only" if passed["other"] else "neither")
        )
        totals[label] += 1
    return {
        "n": len(votes),
        "counts": {
            k: totals[k] for k in ("same_only", "other_only", "both", "neither")
        },
        "votes": votes,
    }


if __name__ == "__main__":
    result = evaluate()
    path = HERE / "specificity.json"
    if not path.exists():
        write(path, result)
    require(result == read(path), "probe results drift")
    print(result["n"], result["counts"])
