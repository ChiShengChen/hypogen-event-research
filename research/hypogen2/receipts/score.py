"""Score frozen questions, decisions, counterfactual worlds and exact receipt replies."""

from collections import Counter
from fractions import Fraction
from itertools import permutations

from research.hypogen2.compiler.replay import report
from research.hypogen2.compiler_blind.isolated.score import ledgers
from research.hypogen2.p4.design import compact, read, require, tokens, write
from research_app.earnings import EarningsError

from .design import (
    HERE,
    JUDGES,
    LEDGERS,
    NEXT,
    SLOTS,
    build,
    live,
    packets,
    retrieve,
    seal,
    second,
    sheets,
    summary,
    table,
)

METRICS = (
    "correct",
    "wrong",
    "unresolved",
    "conflict",
    "unavailable",
    "unconfirmed",
    "reads",
)


def draft(r, raw, size):
    class Recorded:
        def _generate(self, schema, instruction, data):
            require(
                data == r["view"]
                and instruction == live.PROMPT
                and schema is live.Answer,
                "generator",
            )
            return raw

    detail = {"tokens": size, "mapping": {}}
    try:
        require(size <= 900, "token limit")
        result = live.generate(report(r["view"]), Recorded())
        require(result["proposal"] is not None, result["gap"])
        p = live.Proposal(**result["proposal"])
        columns = {v[0]: (k, v[1]) for k, v in r["fields"].items()}
        require(
            all(f.label in columns and f.unit == columns[f.label][1] for f in p.fields),
            "field or unit mismatch",
        )
        tx = {f.symbol: columns[f.label][0] for f in p.fields}
        trees = live.compile_rules(r["view"]["event"], p)
        reference = live.compile_rules(
            r["view"]["event"], live.Proposal(**r["proposal"])
        )
        refs = {k: [] for k in SLOTS}
        predictions = {k: [] for k in trees}
        for record in ledgers(len(columns)):
            rows = [
                dict(zip(r["fields"], map(Fraction, x), strict=True)) for x in record
            ]
            remapped = [{k: row[v] for k, v in tx.items()} for row in rows]
            for k, t in reference.items():
                refs[k].append(live.math.evaluate(t, rows))
            for k, t in trees.items():
                predictions[k].append(live.math.evaluate(t, remapped))
        require(len(set(map(tuple, refs.values()))) == 4, "reference alias")
        detail["mapping"] = {
            k: next((i for i, s in refs.items() if s == sig), None)
            for k, sig in predictions.items()
        }
        records = sheets(r, fields=tx)
        live.predictions(trees, p, records)
        return detail, (p, records)
    except (EarningsError, ValueError) as exc:
        return detail | {"issue": str(exc)}, None


def product(r, ys, world, inputs, match, budget, guard=False):
    if not inputs:
        return "unavailable", [], []
    p, records = inputs
    body = live.Inquiry(
        proposal=p, batches=records, complete=True, budget=budget, cross_check=guard
    )
    tickets = []
    while True:
        reply = live.plan(report(r["view"]), body)
        query = reply["next"]
        if not query:
            break
        q = query["ticket"]
        require(q not in tickets and len(tickets) < budget, "repeat or overdraw")
        tickets.append(q)
        body.readings.append(
            live.Reading(
                key=query["key"], source="模擬結清單 " + q, amount=ys[q][world]
            )
        )
    active = reply["active"]
    if not active:
        verdict = "conflict"
    elif len(active) > 1:
        verdict = "unresolved"
    elif reply["status"] == "unconfirmed":
        verdict = "unconfirmed"
    else:
        verdict = "correct" if match[active[0]] == world else "wrong"
    return verdict, tickets, active


def tally(results):
    c = Counter(v[0] for v in results)
    c["reads"] = sum(len(v[1]) for v in results)
    return {k: c[k] for k in METRICS}


def fixed(ys, order, world):
    keep = list(SLOTS)
    used = []
    for ticket in order:
        used.append(ticket)
        keep = [k for k in keep if ys[ticket][k] == ys[ticket][world]]
        if len(keep) == 1:
            break
    return ("correct" if len(keep) == 1 else "unresolved", used, keep)


def closed(r, ys, ticket, archive="archive"):
    def batch(order):
        return tally([fixed(ys, order, w) for w in SLOTS])

    def random_mean(rows):
        return {k: sum(row[k] for row in rows) / len(rows) for k in METRICS}

    one = [batch([q]) for q in LEDGERS]
    two = [batch(order) for order in permutations(LEDGERS, 2)]
    p = live.Proposal(**r["proposal"])
    product_inputs = (p, sheets(r, archive))
    result = {
        "none": batch([]),
        "first": one[0],
        "random1": random_mean(one),
        "random2": random_mean(two),
        "fixed2": max(two, key=lambda v: (v["correct"], -v["reads"])),
        "all": batch(LEDGERS),
    }
    if archive == "archive":
        result["reader"] = batch([ticket] if ticket else [])
    paths = {}
    for b in (1, 2):
        traces = [
            product(r, ys, w, product_inputs, {k: k for k in SLOTS}, b) for w in SLOTS
        ]
        result["plan" + str(b)] = tally(traces)
        paths[str(b)] = [v[1] for v in traces]
        require(
            not any(v[0] not in ("correct", "unresolved") for v in traces),
            "false identification",
        )
    require(
        result["plan1"]["correct"] == max(v["correct"] for v in one),
        "one-step optimality",
    )
    require(
        result["fixed2"]["correct"]
        <= result["plan2"]["correct"]
        <= result["all"]["correct"],
        "two-step bounds",
    )
    return result, paths


def reviews(answers, maps):
    votes = {}
    for j in JUDGES:
        require(set(maps[j]) == set(answers[j]), "review coverage")
        for i, item in answers[j].items():
            require(
                all(type(item[k]) is int and item[k] in (0, 1) for k in ("gap", "test"))
                and item["reason"].strip(),
                "review",
            )
            votes.setdefault(maps[j][i], {})[j] = [item["gap"], item["test"]]
    return votes


def assess(pick, truth, keep):
    rank = pick["rank"]
    require(
        sorted(rank) == list(SLOTS)
        and set(pick["keep"]) <= set(SLOTS)
        and len(set(pick["keep"])) == len(pick["keep"])
        and pick["pick"] in (None, *SLOTS),
        "ranking",
    )
    return {
        "top": rank[0] == truth,
        "set": sorted(pick["keep"]) == sorted(keep),
        "decision": pick["pick"] == (keep[0] if len(keep) == 1 else None),
        "unique": len(keep) == 1,
        "abstained": pick["pick"] is None,
        "correct_pick": pick["pick"] == truth,
    }


def metrics(rows):
    return {
        method: {k: round(sum(row[method][k] for row in rows), 6) for k in METRICS}
        for method in rows[0]
    }


def stats(details, votes):
    cases = list(details.values())

    def count(f):
        return sum(bool(f(c)) for c in cases)

    def contrast(a, b):
        return {
            "gains": count(lambda c: not c[a]["top"] and c[b]["top"]),
            "losses": count(lambda c: c[a]["top"] and not c[b]["top"]),
        }

    variants = ("one", "two", "guard")
    return {
        "n": len(cases),
        "joint_review": count(lambda c: c["dual"]),
        "controls_passing": sum(
            all(a == [1, 1] for a in v.values())
            for i, v in votes.items()
            if i.startswith("control")
        ),
        "generated": count(lambda c: "issue" not in c["draft"]),
        "max_response": max(c["draft"]["tokens"] for c in cases),
        "coverage": sum(c["coverage"] for c in cases),
        "all_covered": count(lambda c: c["coverage"] == 4),
        "ranking": {
            a: {k: count(lambda c, a=a, k=k: c[a][k]) for k in cases[0][a]}
            for a in ("before", "preview", "answer")
        },
        "changes": {a: contrast(a, "answer") for a in ("before", "preview")},
        "closed": metrics([c["closed"] for c in cases]),
        "unfiltered": metrics([c["unfiltered"] for c in cases]),
        "open": metrics([c["open"] for c in cases]),
        "joint": {
            v: sum(c["open"][v]["correct"] for c in cases if c["dual"])
            for v in variants
        },
        "missed_truth": {
            v: tally(
                [
                    trace
                    for c in cases
                    for w, trace in c["traces"][v].items()
                    if w not in c["draft"]["mapping"].values()
                ]
            )
            for v in variants
        },
    }


def run(counter=None):
    cases = read(HERE / "cases.json")
    worlds = read(HERE / "worlds.json")
    raw = read(HERE / "first.json")
    follow = read(HERE / "second.json")
    records = build(cases)
    books = packets(records)
    require(seal(cases, books, worlds) == read(HERE / "lock.json"), "first stage drift")
    again, maps = second(records, raw, worlds)
    require(
        {"first": summary(raw), "books": summary(again)}
        == read(HERE / "second_lock.json"),
        "second stage drift",
    )
    require(set(follow) == set(NEXT + JUDGES) and set(raw) == set(books), "roles")
    votes = reviews(follow, maps)
    all_raw = raw | follow
    sizes = {}
    costs = Counter()
    stored = read(HERE / "usage.json") if counter is None else None
    for role, packet in (books | again).items():
        sizes[role] = {}
        for i, q in packet["items"].items():
            sizes[role][i] = (
                [
                    counter(
                        compact({"instruction": packet["instruction"], "items": {i: q}})
                    ),
                    counter(compact({i: all_raw[role][i]})),
                ]
                if counter
                else stored[role][i]
            )
            costs[role[:-1]] += sum(sizes[role][i])
    drafts = retrieve(records, raw, "open")
    choice = retrieve(records, raw, "choice")
    panels = {a: retrieve(records, follow, a) for a in ("preview", "answer")}
    details = {}
    for q, r in records.items():
        y = table(r)
        w = worlds[q]
        t = choice[q]["ticket"]
        sample = y.get(t)
        expected = [k for k in SLOTS if sample is None or sample[k] == sample[w]]
        before = {"top": choice[q]["rank"][0] == w}
        phases = {
            a: assess(panels[a][q], w, list(SLOTS) if a == "preview" else expected)
            for a in panels
        }
        closed_scores, paths = closed(r, y, t)
        natural, _ = closed(r, table(r, "raw"), None, "raw")
        review = votes[q]
        dual = all(s == [1, 1] for s in review.values())
        length = sizes["open" + str((int(q[1:]) - 1) % 2)][q][1]
        d, inputs = draft(r, drafts[q], length)
        coverage = len(set(d["mapping"].values()) - {None})
        traces = {
            v: {
                i: list(product(r, y, i, inputs, d["mapping"], b, guard)) for i in SLOTS
            }
            for v, b, guard in (
                ("one", 1, False),
                ("two", 2, False),
                ("guard", 2, True),
            )
        }
        details[q] = {
            "issuer": r["view"]["issuer"],
            "kind": r["kind"],
            "truth": w,
            "dual": dual,
            "draft": d,
            "coverage": coverage,
            "query": t,
            "paid": sample[w] if sample else None,
            "predictions": sample,
            "keep": expected,
            "before": before,
            **phases,
            "closed": closed_scores,
            "paths": paths,
            "unfiltered": natural,
            "open": {v: tally(list(rows.values())) for v, rows in traces.items()},
            "traces": traces,
        }
    return {
        "summary": stats(details, votes) | {"visible_tokens": dict(costs)},
        "votes": votes,
        "cases": details,
    }, sizes


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--save", action="store_true")
    results, usage = run(tokens())
    if p.parse_args().save:
        write(HERE / "results.json", results)
        write(HERE / "usage.json", usage)
    else:
        require(
            results == read(HERE / "results.json")
            and usage == read(HERE / "usage.json"),
            "replay differs",
        )
    print(compact(results["summary"]))
