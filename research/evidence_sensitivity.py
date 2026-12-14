"""Post hoc stress tests of the fixed symbolic decoder. No simulated LLM responses."""

from itertools import permutations
import json
import numpy as np
from research.decision_utility import save
from research.evidence_queries import KEYS, View, Test, allowed, prior, support, win
from research.evidence_experiment import ROOT, lookup, sources

POLICIES = ("first", "sign", "magnitude", "selected")
ORDERS = ["".join(p) for p in permutations(KEYS)]


def decode(v, x):
    p = (prior(v, x)[:, None] * win(x)).sum(axis=0).round(12)
    return "".join(k for k, w in zip(KEYS, p) if w == p.max())


def score(choices, actual, order):
    choice = next(k for k in order if k in choices)
    return int(choice in actual)


def replay():
    truth = {r["id"]: r["x"] for r in sources()}
    design = json.loads((ROOT / "design.json").read_text())
    for g, items in design.items():
        for r in items.values():
            i = r["id"]
            v = View(**r["view"])
            x = support(v)
            y = truth[i]
            actual = "".join(k for k, z in zip(KEYS, y) if abs(z) == max(map(abs, y)))
            for a in POLICIES:
                test = Test(**r["tests"][a])
                branch = allowed(x, test, lookup(test, y))
                right = decode(v, x[branch])
                # A contradictory observation would be discarded. No new
                # evidence is purchased by 'first', so it always ignores flips.
                wrong = decode(v, x[~branch]) if (~branch).any() else decode(v, x)
                yield dict(
                    id=i,
                    issuer=g.split("-")[0],
                    method=a,
                    truth=actual,
                    optimal=right,
                    if_flipped=wrong,
                    contradiction=int(branch.all()),
                    tied=int(len(right) > 1),
                    **{order: score(right, actual, order) for order in ORDERS},
                    wrong=score(wrong, actual, KEYS),
                )


def summarize(rows):
    for group in ["all", "CL", "DOW", "KO", "PEP"]:
        for a in POLICIES:
            sub = [
                r
                for r in rows
                if r["method"] == a and (group == "all" or r["issuer"] == group)
            ]
            counts = {order: sum(r[order] for r in sub) for order in ORDERS}
            good = counts[KEYS]
            flipped = sum(r["wrong"] for r in sub)
            yield dict(
                group=group,
                method=a,
                n=len(sub),
                tied=sum(r["tied"] for r in sub),
                **counts,
                uniform_order=round(np.mean(list(counts.values())), 6),
                wrong=flipped,
                contradiction=sum(r["contradiction"] for r in sub),
                **{
                    f"error_{j}pct": round(good + (flipped - good) * j / 100, 5)
                    for j in (5, 10, 15, 20)
                },
            )


def main():
    data = list(replay())
    save(ROOT / "sensitivity_cases.csv", data)
    save(ROOT / "sensitivity.csv", list(summarize(data)))


if __name__ == "__main__":
    main()
