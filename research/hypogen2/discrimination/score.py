"""Verify the three packet locks and replay every policy on the same blinded replies."""

from collections import Counter, defaultdict
from pathlib import Path

from research.hypogen2.discovery.score import render
from research.hypogen2.hybrid.score import paired_effect
from research.hypogen2.p4.design import compact, digest, read, require, write

from .design import ARMS, HERE, active, stages

PHASES = ("first", "second", "review")
OUTCOMES = ("correct", "wrong", "unresolved", "conflict")


def grade(raw, keys, traces):
    require(set(raw) == set(keys) == {"judge0", "judge1"}, "review roles")
    votes = defaultdict(list)
    for role, mapping in keys.items():
        require(set(mapping) == set(raw[role]), "review ids")
        for alias, key in mapping.items():
            x = raw[role][alias]
            pair = [x["complete"], x["neutral"]]
            require(
                x["reason"].strip()
                and all(type(a) is int and a in (0, 1) for a in pair),
                "rating",
            )
            votes[key].append(pair)

    def count(items):
        selected = [votes[k] for k in items]
        require(all(len(v) == 2 for v in selected), "missing vote")
        return {
            "n": len(items),
            "both_pass": sum(v == [[1, 1], [1, 1]] for v in selected),
            "agree": sum(x == y for x, y in selected),
            "passes": [sum(v[j] == [1, 1] for v in selected) for j in range(2)],
        }

    groups = {
        arm: {
            (q, digest(rows))
            for q, record in traces.items()
            for t in record[arm].values()
            for rows in t["rows"]
        }
        for arm in ARMS
    }
    real = set.union(*groups.values())
    controls = {(q, k) for q, k in votes if k == "control"}
    require(real | controls == set(votes) and len(controls) == 4, "review coverage")
    return {
        "prompts": count(real),
        "controls": count(controls),
        "arms": {a: count(s) for a, s in groups.items()},
    }


def totals(traces):
    out = {}
    for arm in ARMS:
        rows = [t for e in traces.values() for t in e[arm].values()]
        counts = Counter(t["status"] for t in rows)
        out[arm] = {s: counts[s] for s in OUTCOMES} | {
            "questions": sum(t["questions"] for t in rows),
            "rows": sum(t["cost"] for t in rows),
            "missing": sum(t["answers"].count(None) for t in rows),
            "asked_twice": sum(t["questions"] == 2 for t in rows),
        }
    return out


def sensitivity(trials):
    out = []
    for pct in (100, 70, 0):
        for price in (0, 50, 500, 1500):
            picks = []
            cfg = active.Settings(answer_pct=pct, price_millibits=price)
            for t in trials.values():
                options = active.policy(t.bank, t.weights, cfg)(
                    t.all, cfg.budget, cfg.attempts
                )
                if options and options[0].net > 1e-12:
                    picks.append(options[0])
            means = {
                name: round(sum(getattr(o, name) for o in picks) / len(trials), 6)
                for name in ("bits", "net", "effort")
            }
            out.append(
                dict(answer_pct=pct, price_millibits=price, started=len(picks), **means)
            )
    return out


def replay(cases, raw):
    require(set(raw) == set(PHASES), "phases")
    trials, answers, mapping = stages(cases, lambda phase, books, stamp: raw[phase])

    def run(replies=None, drop=False):
        return {
            q: {
                a: {
                    t.ids[w]: t.trace(a, w, replies, w if drop else None) for w in t.all
                }
                for a in ARMS
            }
            for q, t in trials.items()
        }

    observed = run(answers)
    delta = {}
    for q, event in observed.items():
        row = totals({q: event})
        delta[q] = row["active"]["correct"] - row["greedy"]["correct"]
    lookup = {(q, p.rows): p.outputs for q, t in trials.items() for p in t.bank}
    errors = []
    for (q, w, rows), value in answers.items():
        expected = lookup[q, rows][w]
        if value != expected:
            errors.append(
                {
                    "event": q,
                    "world": trials[q].ids[w],
                    "rows": list(map(list, rows)),
                    "answer": value,
                    "expected": expected,
                }
            )
    return {
        "answers": digest(raw),
        "agreement": {
            "unique": len(answers),
            "matched": len(answers) - len(errors),
            "missing": list(answers.values()).count(None),
            "differences": errors,
        },
        "blind": totals(observed),
        "primary": paired_effect(list(delta.values())) | {"by_event": delta},
        "review": grade(raw["review"], mapping, observed),
        "oracle": totals(run()),
        "truth_absent": totals(run(drop=True)),
        "sensitivity": sensitivity(trials),
        "events": observed,
    }


def collect(folder):
    cases = read(folder / "cases.json")
    raw = {
        phase: {
            name: read(folder / (name + "_out.json"))
            for name in read(HERE / (phase + "_lock.json"))["books"]
        }
        for phase in PHASES
    }
    result = replay(cases, raw)
    write(HERE / "cases.json", cases)
    for name, v in (("answers", raw), ("results", result)):
        with (HERE / (name + ".json")).open("x", encoding="utf8") as stream:
            stream.write(render(v) + "\n")
    return result


def verify():
    result = replay(read(HERE / "cases.json"), read(HERE / "answers.json"))
    require(result == read(HERE / "results.json"), "changed discrimination replay")
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path)
    args = parser.parse_args()
    result = collect(args.collect) if args.collect else verify()
    print(compact({k: v for k, v in result.items() if k != "events"}))
