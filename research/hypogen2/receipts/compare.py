"""Same-event follow-up. Never feed hidden keys or numerical tests to the planner."""

from collections import Counter
from fractions import Fraction

from research.hypogen2.compiler.replay import report
from research.hypogen2.compiler_blind.isolated.score import ledgers
from research.hypogen2.p4.design import compact, read, require, tokens, write
from research_app.earnings import EarningsError

from .design import HERE, SLOTS, build, live, retrieve, sheets, table
from .score import metrics, product, tally
from .supplement import EXTRA, RATERS, extra, prepare, seal

ARMS = ("repeat", "challenge")


def vectors(r, p):
    """Score independently of archive selection. Never remove tied candidates."""
    mapping = {v[0]: k for k, v in r["fields"].items()}
    tx = {f.symbol: mapping[f.label] for f in p.fields}
    inputs = [
        [
            {k: Fraction(row[list(r["fields"]).index(t)]) for k, t in tx.items()}
            for row in ledger
        ]
        for ledger in ledgers(len(mapping))
    ]
    expr = live.compile_rules(r["view"]["event"], p)
    return {
        k: tuple(live.math.evaluate(tree, x) for x in inputs)
        for k, tree in expr.items()
    }, tx


def merge(r, p, mode, reply, packet, size):
    class Recorded:
        def _generate(self, schema, prompt, data):
            require(
                schema is extra.Extra and prompt == packet[0] and data == packet[1],
                "changed packet",
            )
            return reply

    try:
        if size > 450:
            raise EarningsError("token limit")
        return extra.extend(
            report(r["view"]), p, Recorded(), challenge=mode == "challenge"
        )
    except EarningsError as exc:
        return {"added": 0, "skipped": [str(exc)], "proposal": p.model_dump()}


def compare(r, draft, ref, raw, packet, mode, size):
    result = merge(r, draft, mode, raw, packet, size)
    candidate = extra.Candidates(**result.pop("proposal"))
    signals, tx = vectors(r, candidate)
    mapping = {
        k: next((i for i, s in ref.items() if s == y), None) for k, y in signals.items()
    }
    inputs = (candidate, sheets(r, fields=tx))
    ys = table(r)
    traces = {
        v: {w: list(product(r, ys, w, inputs, mapping, b, g)) for w in SLOTS}
        for v, b, g in (("one", 1, False), ("two", 2, False), ("guard", 2, True))
    }
    scores = {v: tally(list(rows.values())) for v, rows in traces.items()}
    duplicates = sum(
        verdict == "unresolved" and all(mapping[k] == w for k in kept)
        for w, (verdict, used, kept) in traces["two"].items()
    )
    return {
        **result,
        "mapping": mapping,
        "coverage": len(set(mapping.values()) - {None}),
        "extra_aliases": len(signals) - len(set(signals.values())),
        "alias_unresolved": duplicates,
        "scores": scores,
        "traces": traces,
    }


def run(counter=None):
    first = read(HERE / "first.json")
    raw = read(HERE / "additions.json")
    base = read(HERE / "results.json")
    records = build(read(HERE / "cases.json"))
    books, maps = prepare(records, first)
    require(seal(books) == read(HERE / "supplement_lock.json"), "follow-up drift")
    require(set(raw) == set(EXTRA + RATERS), "roles")
    counts = Counter()
    sizes = {}
    stored = None if counter else read(HERE / "supplement_usage.json")
    votes = {}
    for role, packet in books.items():
        require(set(raw[role]) == set(packet["items"]), "missing item")
        sizes[role] = {}
        for i, q in packet["items"].items():
            a = raw[role][i]
            sizes[role][i] = (
                [
                    counter(
                        compact({"instruction": packet["instruction"], "items": {i: q}})
                    ),
                    counter(compact({i: a})),
                ]
                if counter
                else stored[role][i]
            )
            counts[role[:-1]] += sum(sizes[role][i])
            if role in RATERS:
                require(
                    all(type(a[k]) is int and a[k] in (0, 1) for k in ("gap", "test"))
                    and a["reason"].strip(),
                    "vote",
                )
                votes.setdefault(maps[role][i], {})[role] = [a["gap"], a["test"]]
    drafts = retrieve(records, first, "open")
    details = {}
    for q, r in records.items():
        p = live.Proposal(**drafts[q]["proposal"])
        d = {
            v: all(a == [1, 1] for a in votes[v + q].values())
            for v in ("original", "explicit")
        }
        ref, _ = vectors(r, live.Proposal(**r["proposal"]))
        for mode in ARMS:
            role = mode + str((int(q[1:]) - 1) % 2)
            packet = books[role]
            d[mode] = compare(
                r,
                p,
                ref,
                raw[role][q],
                (packet["instruction"], packet["items"][q]),
                mode,
                sizes[role][q][1],
            )
            current = d[mode]["mapping"]
            require(
                all(
                    current[k] == v
                    for k, v in base["cases"][q]["draft"]["mapping"].items()
                ),
                "first draft drift",
            )
        details[q] = d
    result = {
        "visible_tokens": dict(counts),
        "max_response": max(v[1] for k in EXTRA for v in sizes[k].values()),
    }
    for k in ("original", "explicit"):
        result[k] = sum(d[k] for d in details.values())
    for mode in ARMS:
        rows = [d[mode] for d in details.values()]
        result[mode] = {
            k: sum(row[k] for row in rows)
            for k in ("added", "coverage", "extra_aliases", "alias_unresolved")
        }
        result[mode].update(
            all_covered=sum(row["coverage"] == 4 for row in rows),
            scores=metrics([row["scores"] for row in rows]),
        )
    return {"summary": result, "cases": details, "votes": votes}, sizes


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    results, usage = run(tokens())
    if args.save:
        write(HERE / "supplement_results.json", results)
        write(HERE / "supplement_usage.json", usage)
    else:
        require(
            results == read(HERE / "supplement_results.json")
            and usage == read(HERE / "supplement_usage.json"),
            "supplement mismatch",
        )
    print(compact(results["summary"]))
