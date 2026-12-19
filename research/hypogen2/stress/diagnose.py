"""Post-hoc ceiling and diversity-only control. The ceiling sees the hidden rule.

The oracle may choose any fresh positive grid bill, including ones that do not
split the visible list. A pair proves a contradiction iff their sets of
surviving visible rules are disjoint. This is a per-world oracle, not a policy.
"""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations

from research.hypogen2.p4.design import read, require, write
from research_app import receipt_challenge as old
from research_app import receipt_stress as stress

from . import replay


def min_questions(groups, budget=3):
    # One shortest bill per surviving set suffices. A nonempty set cannot
    # contradict itself. Independent bills cannot simply be concatenated.
    cheapest = {}
    for length, keep in groups:
        if length <= budget:
            cheapest[keep] = min(cheapest.get(keep, length), length)
    if frozenset() in cheapest:
        return 1
    if any(
        a + b <= budget and x.isdisjoint(y)
        for (x, a), (y, b) in combinations(cheapest.items(), 2)
    ):
        return 2
    return None


def ceiling(trial, truth):
    # All-equal bills retain every visible rule, so omitting them cannot
    # create or destroy a witness of at most two questions.
    return min_questions(
        (
            len(b.rows),
            frozenset(
                i for i in trial.all if i != truth and b.outputs[i] == b.outputs[truth]
            ),
        )
        for b in trial.bank
    )


class OnlyVariety(replay.Variety):
    """Never consult any alternative's amount when ordering either step."""

    def merit(self, rows, amounts, matches):
        return stress.variety(rows, self.units)


def control(t, w):
    report = {"target": t.c["issuer"], "event_text": t.c["event"], "horizon": "本期"}
    p = t.p.model_dump()
    p["rules"].pop(w)
    request = old.Request(context=p)
    game = OnlyVariety(report, request)

    def step():
        return stress._replay(report, request, game)

    def respond(q):
        values = old._values(q["rows"])
        amount = replay.live.exact(replay.live.math.evaluate(t.trees[t.ids[w]], values))
        return replay.live.Reading(key=q["key"], amount=amount, source="模擬精確回覆")

    result = step()
    while result["next"]:
        request.replies.append(respond(result["next"]))
        result = step()
    first = result["status"] == "singleton"
    if result["challenge"] and result["challenge"]["next"]:
        request.challenge = respond(result["challenge"]["next"])
        result = step()
    return {
        "first": int(first),
        "wrong": int(result["status"] == "singleton"),
        "questions": 2 - result["attempts_left"],
        "rows": result["spent"],
    }


def evaluate(item):
    q, c, record = item
    t = replay.design.Trial(c, q)
    require(t.c["issuer"] == record["issuer"], "issuer")
    result = {}
    for w, k in enumerate(t.ids):
        entry = record["cases"][k]
        best = ceiling(t, w)
        require(best or entry["after"] != "conflict", "unattainable conflict")
        result[k] = {
            "min_questions": best,
            "wrong": int(entry["after"] == "wrong"),
            "control": control(t, w),
        }
    return (q, result)


def summarize(events):
    counts = Counter()
    total = Counter()
    deltas = []
    for _, entries in events:
        deltas.append(sum(e["control"]["wrong"] - e["wrong"] for e in entries.values()))
        for e in entries.values():
            label = {1: "one", 2: "two", None: "no_witness"}[e["min_questions"]]
            counts[label] += 1
            counts["wrong_" + label] += e["wrong"]
            total.update(e["control"])
    return {
        "ceiling": dict(counts),
        "diversity_only": dict(total),
        "wrong_reduction": replay.paired_effect(deltas),
    }


def diagnose(workers=4):
    traces = read(replay.HERE / "traces.json")
    results = read(replay.HERE / "results.json")
    external = []
    data = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for b in replay.BATCHES:
            events = list(
                pool.map(evaluate, [(q, c, traces[b][q]) for q, c in replay.inputs(b)])
            )
            data[b] = summarize(events)
            require(
                data[b]["diversity_only"]["first"]
                == results[b]["absent"]["variety"]["wrong"],
                "control drift",
            )
            if b != "discrimination":
                external.extend(events)
    data["other_52"] = summarize(external)
    return data


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    result = diagnose()
    if args.record:
        write(replay.HERE / "diagnosis.json", result)
    else:
        require(result == read(replay.HERE / "diagnosis.json"), "diagnosis drift")
    print(result["other_52"])
