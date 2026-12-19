"""Replay archived formula worlds. Only the oracle sees the omitted formula."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
from itertools import pairwise
from pathlib import Path

from research.hypogen2.discrimination import design
from research.hypogen2.hybrid.score import paired_effect
from research.hypogen2.p4.design import read, require, write
from research_app import receipt_challenge as old
from research_app import receipt_inquiry as live
from research_app import receipt_stress as stress

HERE = Path(__file__).resolve().parent
BATCHES = ("discrimination", "hybrid", "discovery", "receipts")
ARMS = ("original", "legacy", "gap", "variety", "swap", "check", "both")
OUTCOMES = ("wrong", "correct", "conflict", "unresolved")
CONDITIONS = ("absent", "full", "retained")


class Plain(stress.Planner):
    def rerank(self, choice, keep, blocked, matches):
        return choice, {}


class Gap(stress.Planner):
    def rerank(self, choice, keep, blocked, matches):
        def key(b):
            values = sorted({Fraction(b.outputs[i]) for i in keep})
            return min(b - a for a, b in pairwise(values))

        return replace(
            choice, probe=max(self.peers(choice.probe, keep, blocked), key=key)
        ), {}


class Variety(stress.Planner):
    def rerank(self, choice, keep, blocked, matches):
        return super().rerank(choice, keep, blocked, {})


def summarize(rows):
    summary = {}
    for arm in ARMS:
        counts = Counter(r[arm][0] for r in rows)
        summary[arm] = {
            **{k: counts[k] for k in OUTCOMES},
            "questions": sum(r[arm][1] for r in rows),
            "rows": sum(r[arm][2] for r in rows),
        }
    checks = [r["uniform"] for r in rows if "uniform" in r]
    summary["matched"] = {
        "opportunities": len(checks),
        "rejected": summary["swap"]["wrong"] - summary["both"]["wrong"],
        "uniform_rejections": round(float(sum(Fraction(a, b) for a, b in checks)), 6),
    }
    return summary


def simulate(t, visible, truth, methods, question_log):
    """One oracle. Every planner gets the same visible list, never a truth flag."""
    game = methods["swap"]
    report, request = methods["inputs"]
    tree = t.trees[t.ids[truth]]
    row = {}

    def oracle(values):
        return live.exact(live.math.evaluate(tree, values))

    def grade(r):
        kept = tuple(visible[int(k[1:]) - 1] for k in r["active"])
        if not kept:
            status = "conflict"
        elif len(kept) > 1:
            status = "unresolved"
        else:
            status = "correct" if kept == (truth,) else "wrong"
        questions = 2 - r["attempts_left"]
        require(0 <= r["spent"] <= 3 and 0 <= questions <= 2, "budget")
        return (status, questions, r["spent"], kept)

    def run(arm, after=None):
        s = request.model_copy(deep=True)
        history = []

        def step():
            key = (arm, tuple(history))
            if key not in question_log:
                question_log[key] = (
                    old.inspect(report, s)
                    if arm == "old"
                    else stress._replay(report, s, methods[arm])
                )
            return question_log[key]

        def respond(q):
            amount = oracle(old._values(q["rows"]))
            history.append((q["key"], amount))
            return live.Reading(key=q["key"], amount=amount, source="模擬精確回覆")

        r = step()
        asked = set()
        log = []
        while r["next"]:
            q = r["next"]
            reading = respond(q)
            s.replies.append(reading)
            rows = tuple(tuple(int(x[k]) for k in game.symbols) for x in q["rows"])
            asked.add(rows)
            log.append((rows, reading.amount))
            r = step()
        before = grade(r)
        if arm == "old":
            require(row["original"] == before, "old plan disagrees")
        else:
            row[arm] = before
        if truth in visible:
            require(
                before == row["original"], "in-list outcome, cost or survivor drift"
            )
        if after:
            audit = r["challenge"]
            if audit and audit["next"]:
                q = audit["next"]
                if arm == "swap":
                    idx = game.ids.index(audit["pick"])
                    options = [
                        (rows, v)
                        for rows, v in game.checks(idx, asked, q["cost"])
                        if len(rows) == q["cost"]
                    ]
                    require(bool(options), "no fresh cost-matched control")
                    differing = sum(
                        oracle(game.values(rows)) != v for rows, v in options
                    )
                    row["uniform"] = (differing, len(options))
                s.challenge = respond(q)
                log.append(
                    (
                        tuple(
                            tuple(int(x[k]) for k in game.symbols) for x in q["rows"]
                        ),
                        s.challenge.amount,
                    )
                )
                r = step()
            row[after] = grade(r)
            if truth in visible:
                require(row[after][3] == before[3], "true candidate rejected")
        if arm == "swap":
            row["path"] = log

    run("original", "check")
    run("old", "legacy")
    run("gap")
    run("variety")
    run("swap", "both")
    return row


def evaluate(item):
    name, c = item
    t = design.Trial(c, name)
    report = {"target": c["issuer"], "event_text": c["event"], "horizon": "本期"}
    groups = {label: [] for label in CONDITIONS}
    records = {}
    for omitted in (None, *t.all):
        visible = tuple(i for i in t.all if i != omitted)
        p = t.p.model_dump()
        p["rules"] = [p["rules"][i] for i in visible]
        req = old.Request(context=p)
        methods = {
            "inputs": (report, req),
            "original": Plain(report, req),
            "gap": Gap(report, req),
            "variety": Variety(report, req),
            "swap": stress.Planner(report, req),
        }
        cache = {}
        for w in t.all:
            group = (
                "full" if omitted is None else "absent" if w == omitted else "retained"
            )
            row = simulate(t, visible, w, methods, cache)
            groups[group].append(row)
            if group == "absent":
                records[t.ids[w]] = {
                    "before": row["original"][0],
                    "legacy": row["legacy"][0],
                    "swap": row["swap"][0],
                    "after": row["both"][0],
                    "path": row["path"],
                    "matched": row.get("uniform"),
                }
    return name, c["issuer"], groups, records


def inputs(batch):
    cases = read(HERE.parent / batch / "cases.json")
    if batch == "discrimination":
        cases = design.permute(cases, "active-queries")
    return [
        (f"{batch[0:2]}-{i:02}" if batch != "discrimination" else f"Q{i:02}", c)
        for i, c in enumerate(cases, 1)
    ]


def aggregate(events):
    groups = {
        k: summarize([row for _, _, g, _ in events for row in g[k]]) for k in CONDITIONS
    }

    def changes(arm, other):
        def diff(r):
            return int(r[arm][0] == "wrong") - int(r[other][0] == "wrong")

        return paired_effect([sum(map(diff, g["absent"])) for _, _, g, _ in events])

    groups["wrong_reduction"] = {
        a + "-" + b: changes(a, b)
        for a, b in [
            ("original", "swap"),
            ("legacy", "both"),
            ("check", "both"),
            ("variety", "swap"),
            ("gap", "swap"),
        ]
    }
    return groups


def replay(workers):
    data = {}
    examples = {}
    external = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for batch in BATCHES:
            events = list(pool.map(evaluate, inputs(batch)))
            data[batch] = aggregate(events)
            if batch != "discrimination":
                external.extend(events)
            print(
                batch, {k: data[batch]["absent"][k]["wrong"] for k in ARMS}, flush=True
            )
            examples[batch] = {
                q: {"issuer": issuer, "cases": r} for q, issuer, _, r in events
            }
    data["other_52"] = aggregate(external)
    data["digests"] = {
        key: sha256(f.read_bytes()).hexdigest()
        for key, f in [
            ("policy", Path(stress.__file__)),
            ("protocol", HERE / "PROTOCOL.md"),
            *((b, HERE.parent / b / "cases.json") for b in BATCHES),
        ]
    }
    return data, examples


if __name__ == "__main__":
    import json

    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    opt = parser.parse_args()
    data, examples = replay(opt.workers)
    if opt.record:
        write(HERE / "results.json", data)
        with (HERE / "traces.json").open("x", encoding="utf8") as f:
            json.dump(examples, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
    else:
        require(read(HERE / "results.json") == data, "summary drift")
        require(
            read(HERE / "traces.json") == json.loads(json.dumps(examples)),
            "replay drift",
        )
    print("other_52", data["other_52"]["absent"])
