"""Post-hoc checks. Do not let structural overlaps influence generation."""

from collections import Counter

from . import score, trial
from .trial import HERE, d


def program(x):
    if not x.args:
        return (x.op,)
    parts = [program(a) for a in x.args]
    if x.op in ("+", "*", "MIN", "MAX"):
        parts.sort()
    return (x.op, *parts)


def analyze():
    events = d.read(HERE / "traces.json")["fresh"]
    seen = {}
    dup = {}
    retained = []
    development = set()
    for ts in (trial.old.trials(), d.trials()):
        for t in ts.values():
            development.update(program(t.trees[k]) for k in t.ids)
    novel = []
    edits = Counter()
    short = []
    for q, c in trial.inputs():
        t = d.original.Trial(c, q)
        identity = tuple(sorted(program(t.trees[k]) for k in t.ids))
        if identity in seen:
            dup[q] = seen[identity]
            continue
        seen[identity] = q
        retained.append(q)
        for k, r in events[q].items():
            if program(t.trees[k]) not in development:
                novel.append(r)
            if r["state"] != "conflict":
                continue
            if not r["prior"]["hit"] and r["combined"]["hit"]:
                edits[r["origins"][0 if r["combined"]["first"] else 1]] += 1
            if r["combined"]["any_hit"] and not r["combined"]["hit"]:
                short.append([q, k])

    def counts(rows):
        return {
            "n": len(rows),
            **{
                a: sum(r.get(a, {}).get("hit", False) for r in rows) for a in trial.ARMS
            },
        }

    dedup = {q: events[q] for q in retained}
    return {
        "repeats": dup,
        "one_per_set": counts([r for e in dedup.values() for r in e.values()]),
        "one_per_set_effect": score.summarize(dedup)["paired"],
        "new_target_after_dedup": counts(novel),
        "new_hit_origins_after_dedup": dict(edits),
        "ranking_misses_after_dedup": short,
    }


if __name__ == "__main__":
    import sys

    results = analyze()
    print(results)
    path = HERE / "sensitivity.json"
    if "--record" in sys.argv:
        d.write(path, results)
    else:
        d.require(results == d.read(path), "sensitivity drift")
