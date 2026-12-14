"""Finite counterexamples: maximizing refutation vs maximizing top-one accuracy."""

from research.prior_score import read, save, worlds, KEYS, bit, partition, union


def counts(ws):
    return {k: sum(k in w["label"] for w in ws) for k in KEYS}


def analysis(i, t):
    x = t["bridge"]
    ws = worlds(x)
    b = max(abs(x[k][0]) for k in "VF")
    mass = counts(ws)
    for h in KEYS:
        if mass[h] != max(mass.values()):
            continue
        _, options = partition(t, h)
        group = []
        for o in options.values():
            row = dict(
                id=i,
                initial=h,
                n=len(ws),
                initial_correct=mass[h],
                question=o["question"],
                refute=o["kill"],
            )
            score = 0
            for ans in (True, False):
                s = [w for w in ws if bit(o["question"], w["P"], w["M"], b) == ans]
                cnt = counts(s)
                peak = max(cnt.values())
                prefix = "yes" if ans else "no"
                row[prefix + "_n"] = len(s)
                row[prefix + "_possible"] = union(s)
                row[prefix + "_best"] = (
                    "".join(k for k in KEYS if cnt[k] == peak) if s else ""
                )
                row[prefix + "_hits"] = peak
                score += peak
            group.append(dict(row, expected_hits_numerator=score))
        high = max(r["refute"] for r in group)
        best = max(r["expected_hits_numerator"] for r in group)
        by_kill = max(
            r["expected_hits_numerator"] for r in group if r["refute"] == high
        )
        for r in group:
            yield dict(r, strict_gap=best - by_kill)


if __name__ == "__main__":
    rows = [
        r for i, t in sorted(read("plan.json")["tasks"].items()) for r in analysis(i, t)
    ]
    save("utility", rows)
