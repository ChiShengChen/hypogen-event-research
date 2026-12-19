"""Compare under equal caps, then under identical three-row bills' costs."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from research.hypogen2.rebuild import score
from research.hypogen2.stress import replay as archive
from research.hypogen2.stress.diagnose import ceiling

from .packets import HERE, d, probe, review, setup, trials

ARMS = ("prior", "joint")


def play(game, report, request, t, w, visible):
    s = request.model_copy(deep=True)
    trace = []
    while True:
        r = d.policy._replay(report, s, game)
        q = r["next"] or (r["challenge"] or {}).get("next")
        if not q:
            break
        amount = d.answer(t.trees[t.ids[w]], q)
        trace.append({"rows": q["rows"], "amount": amount})
        reply = d.live.Reading(key=q["key"], source="模擬精確回覆", amount=amount)
        if r["next"]:
            s.replies.append(reply)
        else:
            s.challenge = reply
    kept = [visible[int(k[1:]) - 1] for k in r["active"]]
    d.require(len(trace) == 2 - r["attempts_left"] <= 2, "attempts")
    d.require(sum(len(x["rows"]) for x in trace) == r["spent"] <= 3, "points")
    if w in visible:
        d.require(w in kept, "in-list truth lost")
    state = (
        "conflict"
        if not kept
        else "unresolved"
        if len(kept) > 1
        else "correct"
        if w in kept
        else "wrong"
    )
    return {"state": state, "questions": len(trace), "rows": r["spent"]}, trace


def controls(game, t, w, reference):
    if not game.detail:
        bad = int(reference["state"] == "wrong")
        return {"eligible": 0, "variety": bad, "small": bad, "uniform": [bad, 1]}
    bank = game.candidates
    tree = t.trees[t.ids[w]]

    def missed(b):
        y = d.live.exact(d.live.math.evaluate(tree, game.values(b.rows)))
        return int(y in b.outputs)

    diversity = max(bank, key=lambda b: d.policy.variety(b.rows, game.units))
    small = max(bank, key=lambda b: game.merit(b.rows, set(b.outputs), game.outside))
    return {
        "eligible": len(bank),
        "variety": missed(diversity),
        "small": missed(small),
        "uniform": [sum(map(missed, bank)), len(bank)],
    }


def evaluate(job):
    tag, c, check_recovery = job
    t = d.original.Trial(c, tag)
    rows = {}
    positive = {"full": [], "retained": []}
    for drop in (None, *t.all):
        report, s = setup(t, drop)
        visible = [v for v in t.all if v != drop]
        plans = {
            "prior": d.policy.Planner(report, s),
            "joint": probe.Planner(report, s),
        }
        for w in t.all:
            record = {}
            for arm, game in plans.items():
                line, trace = play(game, report, s, t, w, visible)
                record[arm] = line
                if w != drop:
                    continue
                line["trace"] = trace
                if check_recovery:
                    line["hit"] = False
                    if line["state"] == "conflict":
                        known = [
                            (d.repair.old._values(x["rows"]), Fraction(x["amount"]))
                            for x in trace
                        ]
                        _, pool = d.repair.propose(report, game, known)
                        forms = [x[1]["formula"] for x in pool[:2]]
                        verify = score.compare(t, w, trace, score.bills(tag, t))
                        line.update(
                            forms=forms, hit=any(verify(f)["hit"] for f in forms)
                        )
            if w != drop:
                positive["full" if drop is None else "retained"].append(record)
                continue
            record["controls"] = controls(plans["joint"], t, w, record["prior"])
            if check_recovery:
                record["prior_min_questions"] = ceiling(t, w)
            rows[t.ids[w]] = record
    return tag, rows, positive


def counts(records, arm):
    xs = [r[arm] for r in records]
    out = Counter(x["state"] for x in xs)
    return {k: out[k] for k in ("correct", "wrong", "unresolved", "conflict")} | {
        "questions": sum(x["questions"] for x in xs),
        "rows": sum(x["rows"] for x in xs),
    }


def summary(events):
    records = [x for _, r, _ in events for x in r.values()]
    a = {k: counts(records, k) for k in ARMS}
    for condition in ("full", "retained"):
        ref = [x for _, _, groups in events for x in groups[condition]]
        a[condition] = {k: counts(ref, k) for k in ARMS}
    changes = Counter((x["prior"]["state"], x["joint"]["state"]) for x in records)
    a["transitions"] = {f"{k} to {v}": n for (k, v), n in sorted(changes.items())}
    deltas = [
        sum(
            (r["prior"]["state"] == "wrong") - (r["joint"]["state"] == "wrong")
            for r in rows.values()
        )
        for _, rows, _ in events
    ]
    a["wrong_reduction"] = archive.paired_effect(deltas)
    matched = [r["controls"] for r in records]
    a["equal_cost"] = {
        "fallback": sum(not x["eligible"] for x in matched),
        "variety_wrong": sum(x["variety"] for x in matched),
        "small_wrong": sum(x["small"] for x in matched),
        "uniform_wrong": round(float(sum(Fraction(*x["uniform"]) for x in matched)), 6),
    }
    if "hit" in records[0]["prior"]:
        a["recovered"] = {k: sum(x[k]["hit"] for x in records) for k in ARMS}
        a["single_witness_in_old_errors"] = sum(
            x["prior"]["state"] == "wrong" and x["prior_min_questions"] == 1
            for x in records
        )
    return a


def replay(workers):
    data = {}
    traces = {}
    batches = {
        "fresh": [(q, t.c) for q, t in trials().items()],
        "development": [(q, t.c) for q, t in d.trials().items()],
    }
    batches.update({b: archive.inputs(b) for b in archive.BATCHES})
    archives = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for name, cases in batches.items():
            jobs = [(q, c, name in ("fresh", "development")) for q, c in cases]
            events = list(pool.map(evaluate, jobs))
            data[name] = summary(events)
            traces[name] = {q: r for q, r, _ in events}
            print(
                name,
                data[name]["prior"],
                data[name]["joint"],
                data[name].get("recovered"),
                flush=True,
            )
            if name in archive.BATCHES:
                prior = d.read(archive.HERE / "results.json")[name]
                for k in ("absent", "full", "retained"):
                    now = data[name] if k == "absent" else data[name][k]
                    d.require(
                        now["prior"] == prior[k]["both"], "baseline " + name + " " + k
                    )
                archives.extend(events)
    data["archive_68"] = summary(archives)
    data["review"] = review(d.read(HERE / "answers.json"))
    data["files"] = {
        p.name: sha256(p.read_bytes()).hexdigest()
        for p in [
            Path(probe.__file__),
            HERE / "PROTOCOL.md",
            HERE / "cases.json",
            HERE / "answers.json",
        ]
    }
    return data, traces


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--record", action="store_true")
    cli.add_argument("--workers", type=int, default=6)
    opts = cli.parse_args()
    data, traces = replay(opts.workers)
    if opts.record:
        d.write(HERE / "results.json", data)
        with (HERE / "traces.json").open("x", encoding="utf8") as f:
            json.dump(traces, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
    else:
        d.require(d.read(HERE / "results.json") == data, "summary drift")
        d.require(d.read(HERE / "traces.json") == traces, "trace drift")
    print(data["fresh"])
