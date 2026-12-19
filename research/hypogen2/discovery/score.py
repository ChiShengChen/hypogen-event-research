"""Replay all five conditions with the same first draft, ledgers and two-read budget."""

from collections import Counter
from pathlib import Path

from research.hypogen2.compiler.replay import report
from research.hypogen2.p4.design import compact, digest, read, require, tokens, write
from research.hypogen2.receipts.compare import vectors
from research.hypogen2.receipts.design import SLOTS, sheets, summary, table
from research.hypogen2.receipts.score import METRICS
from research_app.earnings import EarningsError

from .design import (
    ARMS,
    HERE,
    arms,
    build,
    disc,
    drafts,
    extra,
    first,
    live,
    masked,
    measure,
    seal,
    second,
)

ARCHIVES = ("archive", "sparse")
WARNINGS = (
    "warn_correct",
    "warn_wrong",
    "distinguishable_correct",
    "distinguishable_wrong",
)
STAGES = ("start", "extensions", "reviews")


def votes(books, keys, index, replies):
    result = {}
    scores = Counter()
    for role, b in books.items():
        for alias, card in b["items"].items():
            q = keys[role][alias]
            answers = replies[role][alias]
            require(set(answers) == set(card["options"]), "missing vote")
            for tag, f in card["options"].items():
                a = answers[tag]
                require(
                    all(type(a[k]) is int and a[k] in (0, 1) for k in ("fit", "novel"))
                    and a["reason"].strip(),
                    "vote schema",
                )
                result.setdefault(q, {}).setdefault(f, []).append(
                    [a["fit"], a["novel"]]
                )
                scores["votes"] += 1
                if f == index[q]["control"]:
                    scores["controls"] += 1
                    scores["false_novel"] += a["novel"]
    for group in result.values():
        for left, right in group.values():
            scores["same_fit"] += left[0] == right[0]
            scores["same_novel"] += left[1] == right[1]
    return result, dict(scores)


def restore(cases, answers, usage=None):
    records = build(cases)
    require(seal(cases, records) == read(HERE / "lock.json"), "design drift")
    count = None if usage else tokens()
    sizes = {}
    costs = {}

    def consume(stage, books):
        raw = answers[stage]
        require(set(books) == set(raw), "role names")
        sizes[stage] = measure(books, raw, count) if count else usage[stage]
        for role, b in books.items():
            rs = sizes[stage][role]
            require(set(rs) == set(raw[role]) == set(b["items"]), "item names")
            dest = costs.setdefault(role[:-1], [0, 0])
            for values in rs.values():
                for i, v in enumerate(values):
                    dest[i] += v
        return raw, sizes[stage]

    a, u = consume("start", first(records))
    p = drafts(records, a, u)
    books = second(records, p)
    require(
        read(HERE / "paired_lock.json")
        == {"drafts": summary(a), "usage": digest(u), "books": summary(books)},
        "draft drift",
    )
    b, v = consume("extensions", books)
    options, errors = arms(records, p, books, b, v)
    reviews, keys, index = masked(records, options)
    require(
        read(HERE / "review_lock.json")
        == {
            "extensions": summary(b),
            "usage": digest(v),
            "books": summary(reviews),
            "mapping": digest([keys, index, errors]),
        },
        "extension drift",
    )
    c, _ = consume("reviews", reviews)
    ballots, checks = votes(reviews, keys, index, c)
    return records, options, errors, index, ballots, checks, sizes, costs


def run_world(rep, p, batches, ys, w, match, suggestions):
    """Read only the selected ticket. Do not expose the world to either selector."""
    body = extra.Inquiry(
        proposal=p.model_dump(), batches=batches, complete=True, budget=2
    )
    tickets = []
    while True:
        res = live.plan(rep, body)
        query = res["next"]
        if not query:
            break
        ticket = query["ticket"]
        require(ticket not in tickets and len(tickets) < 2, "overdraw")
        tickets.append(ticket)
        body.readings.append(
            live.Reading(
                key=query["key"], amount=ys[ticket][w], source="模擬結清單 " + ticket
            )
        )
    active = res["active"]
    if not active:
        verdict = "conflict"
    elif len(active) > 1:
        verdict = "unresolved"
    else:
        verdict = "correct" if match[active[0]] == w else "wrong"
    flags = disc.remaining(rep, body, res, suggestions)
    return [verdict, tickets, active, [f["ticket"] for f in flags]]


def outcome(r, p, ref, totals):
    rep = report(r["view"])
    signed = {}
    traces = {key: {w: ["unavailable", [], [], []] for w in SLOTS} for key in ARCHIVES}
    error = ""
    try:
        require(p is not None, "invalid draft")
        require(
            all([f.label, f.unit] in r["fields"].values() for f in p.fields),
            "unmatched field or unit",
        )
    except ValueError as exc:
        error = str(exc)
    else:
        sig, tx = vectors(r, p)
        signed = {
            k: next((i for i, v in ref.items() if y == v), None) for k, y in sig.items()
        }
        alternatives = disc.audit(rep, p)["suggestions"]
        for archive in ARCHIVES:
            batches = sheets(r, archive, fields=tx)
            try:
                traces[archive] = {
                    w: run_world(
                        rep, p, batches, totals[archive], w, signed, alternatives
                    )
                    for w in SLOTS
                }
            except EarningsError as exc:
                error += archive + " " + str(exc)
    scores = {}
    for archive, worlds in traces.items():
        c = Counter()
        for verdict, tickets, _active, flags in worlds.values():
            c[verdict] += 1
            c["reads"] += len(tickets)
            if flags:
                c["warn_" + verdict] += 1
                c["distinguishable_" + verdict] += any(flags)
        scores[archive] = {k: c[k] for k in (*METRICS, *WARNINGS)}
    return {
        "coverage": len(set(signed.values()) - {None}),
        "mapping": signed,
        "scores": scores,
        "traces": traces,
        "error": error,
    }


def summarize(rows):
    metrics = ("coverage", "additions", "passed", "events_with_pass")
    result = {}
    for arm in ARMS:
        items = [row[arm] for row in rows.values()]
        result[arm] = {k: sum(x[k] for x in items) for k in metrics}
        for archive in ARCHIVES:
            result[arm][archive] = {
                k: sum(x["scores"][archive][k] for x in items)
                for k in (*METRICS, *WARNINGS)
            }
    return result


def paired(rows, left, right):
    """Positive differences favor left for coverage/correct. For wrong, lower is better."""
    pairs = {}
    for metric in ("coverage", "correct", "wrong"):

        def value(x, metric=metric):
            return x[metric] if metric == "coverage" else x["scores"]["archive"][metric]

        d = {q: value(row[left]) - value(row[right]) for q, row in rows.items()}
        pairs[metric] = {
            "higher": [q for q, x in d.items() if x > 0],
            "lower": [q for q, x in d.items() if x < 0],
            "equal": sum(x == 0 for x in d.values()),
            "net": sum(d.values()),
        }
    return pairs


def replay(cases, answers, usage=None):
    records, options, errors, index, ballots, checks, sizes, costs = restore(
        cases, answers, usage
    )
    rows = {}
    for q, r in records.items():
        ref, _ = vectors(r, live.Proposal(**r["proposal"]))
        require(
            len(set(ref.values())) == 4
            and all(len(s) == 500 and min(s) >= 0 for s in ref.values()),
            "invalid reference",
        )
        totals = {a: table(r, a) for a in ARCHIVES}
        row = {}
        for arm in ARMS:
            p = options[q][arm]
            d = outcome(r, p, ref, totals)
            additions = index[q]["arms"][arm] if p else []
            accepted = [f for f in additions if ballots[q][f] == [[1, 1], [1, 1]]]
            row[arm] = {
                **d,
                "additions": len(additions),
                "passed": len(accepted),
                "events_with_pass": int(bool(accepted)),
                "joint": accepted,
            }
        rows[q] = row
    return {
        "answers": digest(answers),
        "usage": digest(sizes),
        "costs": costs,
        "review": checks,
        "skipped": errors,
        "summary": summarize(rows),
        "guide_minus_plain": paired(rows, "guide", "plain"),
        "local_minus_single": paired(rows, "local", "single"),
        "events": rows,
    }, sizes


def render(value, level=0):
    """Keep each event/arm on one line for reviewable replay diffs."""
    if level >= 3 or not isinstance(value, dict) or not value:
        return compact(value)
    pad = "  " * level
    lines = [
        pad + "  " + compact(k) + ": " + render(v, level + 1) for k, v in value.items()
    ]
    return "{\n" + ",\n".join(lines) + "\n" + pad + "}"


def collect(folder):
    roles = (
        ("start0", "start1"),
        ("plain0", "guide0", "plain1", "guide1"),
        ("blind0", "blind1"),
    )
    answers = {
        stage: {name: read(folder / (name + "_out.json")) for name in group}
        for stage, group in zip(STAGES, roles, strict=True)
    }
    cases = read(folder / "cases.json")
    results, usage = replay(cases, answers)
    for filename, data in (
        ("cases", cases),
        ("answers", answers),
        ("usage", usage),
    ):
        write(HERE / (filename + ".json"), data)
    with (HERE / "results.json").open("x", encoding="utf8") as f:
        f.write(render(results) + "\n")
    return results


def verify(recount=False):
    expected = read(HERE / "results.json")
    usage = read(HERE / "usage.json")
    result, sizes = replay(
        read(HERE / "cases.json"),
        read(HERE / "answers.json"),
        None if recount else usage,
    )
    require(sizes == usage and expected == result, "replay mismatch")
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--recount", action="store_true")
    args = parser.parse_args()
    out = collect(args.collect) if args.collect else verify(args.recount)
    print(compact({k: v for k, v in out.items() if k != "events"}))
