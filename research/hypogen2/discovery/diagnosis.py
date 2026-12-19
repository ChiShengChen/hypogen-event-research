"""Exploratory decomposition using the four writer references and all six tickets."""

from collections import Counter

from research.hypogen2.p4.design import compact, read, require, write

from .score import ARCHIVES, ARMS, HERE, SLOTS, build, live, table


def run():
    records = build(read(HERE / "cases.json"))
    events = read(HERE / "results.json")["events"]
    out = {}
    for archive in ARCHIVES:
        counts = Counter()
        arms = {a: Counter() for a in ARMS}
        rows = {}
        for q, r in records.items():
            t = table(r, archive)
            one, two = [live.choose(t, SLOTS, t, b).unique for b in (1, 2)]
            signatures = {w: tuple(row[w] for row in t.values()) for w in SLOTS}
            freq = Counter(signatures.values())
            identifiable = [w for w, s in signatures.items() if freq[s] == 1]
            require(one <= two <= len(identifiable), "reference bounds")
            counts.update({"one": one, "two": two, "all": len(identifiable)})
            rows[q] = {"one": one, "two": two, "identifiable": identifiable}
            for arm in ARMS:
                d = events[q][arm]
                for w, (verdict, *_) in d["traces"][archive].items():
                    if w not in identifiable:
                        arms[arm][
                            "correct_despite_reference_tie"
                            if verdict == "correct"
                            else "tied_other"
                        ] += 1
                    elif w not in d["mapping"].values():
                        arms[arm]["absent"] += 1
                    else:
                        arms[arm][verdict] += 1
        out[archive] = {
            "reference": dict(counts),
            "arms": {k: dict(v) for k, v in arms.items()},
            "events": rows,
        }
    return out


if __name__ == "__main__":
    result = run()
    path = HERE / "diagnosis.json"
    if path.exists():
        require(read(path) == result, "diagnostic drift")
    else:
        write(path, result)
    for name, output in result.items():
        print(name, compact(output["reference"]), compact(output["arms"]))
