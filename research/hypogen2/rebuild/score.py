"""Score on unseen bills. No reference formula is supplied to the reconstruction API."""

from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from random import Random

from research.hypogen2.hybrid.score import paired_effect
from research_app.earnings import EarningsError

from . import design as d
from . import review

HERE = d.HERE


def bills(tag, t):
    rng = Random(99731 + int(tag[1:]))
    names = tuple(t.c["fields"])
    batches = [
        [{k: Fraction(rng.randint(1, 6)) for k in names} for _ in range(1 + i % 3)]
        for i in range(256)
    ]
    return batches + [[{k: Fraction(n) for k in names}] for n in range(1, 7)]


def judge(votes, answers):
    packets, keys, methods, stamp = review.blind(answers)
    d.require(stamp == d.read(HERE / "review_lock.json"), "review packet drift")
    d.require(set(packets) == set(votes), "judges")
    approved = {}
    for name, book in packets.items():
        d.require(set(votes[name]) == set(book), "judgments")
        for tag, (p, c, reason) in votes[name].items():
            d.require(
                all(type(v) is int and v in (0, 1) for v in (p, c)) and reason.strip(),
                "invalid vote",
            )
            uid = keys[name][tag]
            approved.setdefault(uid, []).append(bool(p and c))
    summary = {
        "unique": len(approved) - 2,
        "controls_pass": [sum(approved[f"control{i}"]) for i in range(2)],
        "disagreement": sum(
            x[0] != x[1] for k, x in approved.items() if not k.startswith("control")
        ),
    }
    return {k: all(approved[v]) for k, v in methods.items()}, summary


def compare(t, w, log, grid):
    truth = t.trees[t.ids[w]]
    expected = [d.live.math.evaluate(truth, b) for b in grid]

    def test(f):
        try:
            candidate = review.parse(t, f)
            consistent = all(d.answer(candidate, obs) == obs["amount"] for obs in log)
            hit = consistent and all(
                d.live.math.evaluate(candidate, b) == v
                for b, v in zip(grid, expected, strict=True)
            )
            return {"fit": consistent, "hit": hit}
        except EarningsError:
            return {"fit": False, "hit": False}

    return test


def evaluate(item):
    tag, t, slot, raw, approved = item
    grid = bills(tag, t)
    records = {}
    sample = {}
    for w in t.all:
        _, _, control, _ = d.play(t, w, False)
        d.require(t.ids[w] in control["active"], "lost true hypothesis")
        report, req, base, log = d.play(t, w)
        revised = d.repair.inspect(report, req)
        fired = base["status"] == "conflict"
        d.require((revised["state"] != "not_triggered") == fired, "wrong trigger")
        entry = {
            "full": control["status"],
            "status": base["status"],
            "questions": len(log),
            "rows": base["spent"],
            "log": log,
        }
        records[t.ids[w]] = entry
        if t.ids[w] == slot:
            sample["expected"] = [x["amount"] for x in log]
            sample["submitted"] = raw["calc"]
            d.require(len(raw["calc"]) == len(log), "answer length")
        if not fired:
            continue
        test = compare(t, w, log, grid)
        local = [x["formula"] for x in revised["suggestions"].values()]
        prior = [
            x["formula"] for x in list(base["compatible_alternatives"].values())[:2]
        ]
        flags = [test(f)["hit"] for f in local]
        entry.update(
            original=prior,
            local=local,
            old_hit=any(test(f)["hit"] for f in prior),
            hit=any(flags),
            first=bool(flags and flags[0]),
            distinct=revised["distinct"],
        )
        # Diagnose a generation miss separately from a top-two ranking miss.
        game = d.policy.Planner(report, req)
        known = [(d.repair.old._values(x["rows"]), Fraction(x["amount"])) for x in log]
        _, pool = d.repair.propose(report, game, known)
        entry["any_hit"] = any(test(x[1]["formula"])["hit"] for x in pool)
        if revised["next"]:
            q = revised["next"]
            value = d.answer(t.trees[t.ids[w]], q)
            req.followup = d.live.Reading(key=q["key"], source="追加模擬", amount=value)
            post = d.repair.inspect(report, req)
            fits = post["reply"]["fits"]
            d.require(len(log) + 1 <= 2 and post["spent"] <= 3, "followup budget")
            entry["extra"] = {
                "rows": q["cost"],
                "reply": value,
                "fits": fits,
                "hit": any(flags[int(k[1:]) - 1] for k in fits),
            }
        if t.ids[w] == slot:
            for arm, fs in (("local", local), ("free", raw["free"])):
                sample[arm] = [
                    test(f) | {"accepted": approved[f"{tag}/{arm}/{i}"]}
                    for i, f in enumerate(fs)
                ]
    return tag, records, sample


def summary(events):
    rows = [x for e in events.values() for x in e.values()]
    fired = [x for x in rows if x["status"] == "conflict"]
    follow = [x["extra"] for x in fired if "extra" in x]
    deltas = [
        sum(int(x.get("hit", False)) - int(x.get("old_hit", False)) for x in e.values())
        for e in events.values()
    ]
    return {
        "n": len(rows),
        "full": dict(Counter(x["full"] for x in rows)),
        "absent": dict(Counter(x["status"] for x in rows)),
        "questions": sum(x["questions"] for x in rows),
        "rows": sum(x["rows"] for x in rows),
        "empty": sum(not x["local"] for x in fired),
        "old_empty": sum(not x["original"] for x in fired),
        **{k: sum(x[k] for x in fired) for k in ("old_hit", "hit", "first", "any_hit")},
        "paired": paired_effect(deltas),
        "extra": {
            "n": len(follow),
            "rows": sum(x["rows"] for x in follow),
            "rejected": sum(not x["fits"] for x in follow),
            "unique_hit": sum(x["hit"] for x in follow),
            "unique_miss": sum(bool(x["fits"]) and not x["hit"] for x in follow),
        },
    }


def independent(samples):
    payments = [
        a == b
        for s in samples.values()
        for a, b in zip(s["expected"], s["submitted"], strict=True)
    ]
    bad = [q for q, s in samples.items() if s["expected"] != s["submitted"]]
    result = {"calculated": len(payments), "agree": sum(payments), "mismatches": bad}
    for arm in ("local", "free"):
        entries = [s.get(arm, []) for s in samples.values()]
        forms = [r for rows in entries for r in rows]
        result[arm] = {
            "formulas": len(forms),
            "fit": sum(r["fit"] for r in forms),
            "accepted": sum(r["accepted"] for r in forms),
            "events_hit": sum(any(r["hit"] for r in rows) for rows in entries),
            "events_joint": sum(
                any(r["accepted"] and r["hit"] for r in rows) for rows in entries
            ),
        }
    return result


def replay():
    from concurrent.futures import ProcessPoolExecutor

    answers = d.read(HERE / "answers.json")
    votes = d.read(HERE / "votes.json")
    approved, review_stats = judge(votes, answers)
    selected = d.read(HERE / "first_lock.json")["selected"]
    jobs = []
    for i, (q, t) in enumerate(d.trials().items()):
        raw = {role: answers[f"{role}{i % 2}"].get(q) for role in ("calc", "free")}
        jobs.append((q, t.c, selected[q]["slot"], raw, approved))
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_job, jobs))
    records = {q: r for q, r, _ in results}
    samples = {q: s for q, _, s in results}
    return {
        "reconstruction_sha256": sha256(
            Path(d.repair.__file__).read_bytes()
        ).hexdigest(),
        "votes_digest": d.digest(votes),
        "primary": summary(records),
        "review": review_stats,
        "independent": independent(samples),
        "samples": samples,
        "events": records,
    }


def _job(job):
    q, c, *others = job
    return evaluate((q, d.original.Trial(c, q), *others))


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser()
    cli.add_argument("--record", action="store_true")
    args = cli.parse_args()
    out = replay()
    if args.record:
        d.write(HERE / "results.json", out)
    else:
        d.require(out == d.read(HERE / "results.json"), "score drift")
    for name in ("primary", "review", "independent"):
        print(name, out[name])
