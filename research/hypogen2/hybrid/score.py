"""Reconstruct the blinded contrasts, then score sealed responses against hidden rules."""

from collections import Counter
from math import comb
from pathlib import Path
from random import Random

from research.hypogen2.p4.design import compact, digest, read, require, tokens, write
from research.hypogen2.receipts.compare import vectors
from research.hypogen2.receipts.design import SLOTS, live, table

from .design import ARMS, HERE, PHASES, advance, check, engine, initial, prior


def restore(cases, answers, stored=None):
    records, books, lock = initial(cases)
    count = None if stored else tokens()
    state = {}
    sizes = {}
    costs = {}
    require(set(answers) == set(PHASES), "stage inventory")
    for phase in PHASES:
        check(phase, lock)
        raw = answers[phase]
        require(set(raw) == set(books), "booklet inventory")
        sizes[phase] = prior.measure(books, raw, count) if count else stored[phase]
        require(set(sizes[phase]) == set(raw), "usage inventory")
        for name, book in books.items():
            usage = sizes[phase][name]
            require(
                set(usage) == set(raw[name]) == set(book["items"]), "case inventory"
            )
            tag = name.rstrip("0123456789")
            cost = costs.setdefault(tag, {"input": 0, "output": 0, "items": 0})
            for a, b in usage.values():
                cost["input"] += a
                cost["output"] += b
                cost["items"] += 1
        if phase != "review":
            books, lock = advance(records, phase, books, raw, sizes[phase], state)
        else:
            ballots, checks = engine.votes(books, state["mapping"], state["index"], raw)
            state.update(ballots=ballots, checks=checks)
    return records, state, sizes, costs


def paired_effect(deltas):
    # One signed count per notice. Keep the four worlds together in each draw.
    n = len(deltas)
    win = sum(d > 0 for d in deltas)
    loss = sum(d < 0 for d in deltas)
    changed = win + loss
    tail = sum(comb(changed, i) for i in range(min(win, loss) + 1))
    p = min(1, 2 * tail / 2**changed)
    rng = Random(7164)
    samples = sorted(sum(rng.choices(deltas, k=n)) for _ in range(20000))

    def pp(x):
        return round(x * 100 / (n * 4), 4)

    return {
        "higher": win,
        "lower": loss,
        "equal": n - changed,
        "pp": pp(sum(deltas)),
        "interval_pp": [pp(samples[499]), pp(samples[19499])],
        "sign_p": p,
    }


def identifiable(t):
    sig = {w: tuple(row[w] for row in t.values()) for w in SLOTS}
    freq = Counter(sig.values())
    return {w for w, v in sig.items() if freq[v] == 1}


def evaluate(q, r, state):
    pools = state["pools"][q]
    log = state["log"][q]
    ref, _ = vectors(r, live.Proposal(**r["proposal"]))
    totals = {archive: table(r, archive) for archive in engine.ARCHIVES}
    identifiable_sets = {key: identifiable(t) for key, t in totals.items()}
    row = {}
    for arm in ARMS:
        p = pools[arm]
        d = engine.outcome(r, p, ref, totals)
        additions = state["index"][q]["arms"][arm] if p else []
        passed = [
            state["ballots"][q][formula] == [[1, 1], [1, 1]] for formula in additions
        ]
        d.update(
            additions=len(additions),
            passed=sum(passed),
            events_with_pass=int(any(passed)),
        )
        for a, worlds in identifiable_sets.items():
            scores = d["scores"][a]
            scores["identifiable"] = len(worlds)
            scores["absent"] = len(worlds - set(d["mapping"].values()))
            scores["correct_on_identifiable"] = sum(
                d["traces"][a][w][0] == "correct" for w in worlds
            )
        if arm in ("double", "hybrid"):
            info = log.get(arm, {})
            added = info.get("added", False)
            new = False
            if added and d["mapping"]:
                sig, _ = vectors(r, p)
                *previous, last = sig.values()
                new = last not in previous
            d.update(
                second=int(added),
                second_pass=int(added and passed[-1]),
                distinct=int(new),
                split=int(bool(info.get("splits"))),
                split_pass=int(bool(info.get("splits")) and passed[-1]),
                pairs=log.get("pairs", 0),
            )
        row[arm] = d
    return row


def totals(rows):
    summary = {}
    for arm in ARMS:
        items = [r[arm] for r in rows.values()]
        d = {
            k: sum(x[k] for x in items)
            for k, v in items[0].items()
            if isinstance(v, int)
        }
        for a in engine.ARCHIVES:
            d[a] = {
                k: sum(x["scores"][a][k] for x in items) for k in items[0]["scores"][a]
            }
        summary[arm] = d
    return summary


def replay(cases, answers, stored=None):
    records, state, sizes, costs = restore(cases, answers, stored)
    rows = {q: evaluate(q, r, state) for q, r in records.items()}
    deltas = [
        r["hybrid"]["scores"]["archive"]["correct"]
        - r["double"]["scores"]["archive"]["correct"]
        for r in rows.values()
    ]
    return {
        "answers": digest(answers),
        "usage": digest(sizes),
        "costs": costs,
        "review": state["checks"],
        "summary": totals(rows),
        "primary": paired_effect(deltas),
        "hybrid_minus_double": engine.paired(rows, "hybrid", "double"),
        "hybrid_minus_stock": engine.paired(rows, "hybrid", "stock"),
        "log": state["log"],
        "events": rows,
    }, sizes


def collect(folder):
    cases = read(folder / "cases.json")
    answers = {}
    for phase in PHASES:
        names = read(HERE / (phase + "_lock.json"))["books"]
        answers[phase] = {name: read(folder / (name + "_out.json")) for name in names}
    result, usage = replay(cases, answers)
    for name, v in (("cases", cases), ("usage", usage)):
        write(HERE / (name + ".json"), v)
    for name, v in (("answers", answers), ("results", result)):
        with (HERE / (name + ".json")).open("x", encoding="utf8") as stream:
            stream.write(engine.render(v) + "\n")
    return result


def verify(recount=False):
    stored = read(HERE / "usage.json")
    result, sizes = replay(
        read(HERE / "cases.json"),
        read(HERE / "answers.json"),
        None if recount else stored,
    )
    require(sizes == stored and result == read(HERE / "results.json"), "changed replay")
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--recount", action="store_true")
    args = parser.parse_args()
    result = collect(args.collect) if args.collect else verify(args.recount)
    print(compact({k: v for k, v in result.items() if k not in ("log", "events")}))
