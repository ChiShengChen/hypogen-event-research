"""Ask for exact P or M only if a single complete leader set is not certified."""

from collections import defaultdict
from fractions import Fraction
from research.revenue_panel import panel, packet, TEST
from research.revenue_identification import leaders, save, aggregate


def worlds(x):
    if any(x[k][0] != x[k][1] for k in "VF"):
        raise ValueError("requires disclosed V and F")
    v, f = x["V"][0], x["F"][0]
    out = []
    for p in range(x["P"][0], x["P"][1] + 1):
        lo = max(x["M"][0], x["sum"][0] - v - f - p)
        hi = min(x["M"][1], x["sum"][1] - v - f - p)
        for m in range(lo, hi + 1):
            out.append(dict(P=p, M=m, label=leaders(dict(P=p, V=v, M=m, F=f))))
    if not out:
        raise ValueError("inconsistent disclosures")
    return out


def choose(ws, policy):
    if len({w["label"] for w in ws}) == 1:
        return "", Fraction(0)

    def cost(k):
        groups = defaultdict(set)
        for w in ws:
            groups[w[k]].add(w["label"])
        return 1 + Fraction(sum(len(groups[w[k]]) > 1 for w in ws), len(ws))

    k = min("PM", key=cost) if policy == "adaptive" else policy
    return k, cost(k)


def replay(c, stage, policy):
    x = packet(c, "VF", stage == "coarse")
    ws = worlds(x)
    first, risk = choose(ws, policy)
    labels = {w["label"] for w in ws}
    path = ""
    for k in (first + ("M" if first == "P" else "P") if first else ""):
        if len(labels) == 1:
            break
        # Access the held-back disclosure only after fixing the question.
        path += k
        ws = [w for w in ws if w[k] == c["y"][k]]
        labels = {w["label"] for w in ws}
    assert labels == {leaders(c["y"])}
    return dict(
        id=c["id"],
        stage=stage,
        policy=policy,
        asked=path,
        label=next(iter(labels)),
        uniform_cost=float(risk),
        zero=int(not path),
        one=int(len(path) == 1),
        two=int(len(path) == 2),
        cost=len(path),
    )


if __name__ == "__main__":
    rows = [
        replay(c, s, p) for c in panel() for s in TEST for p in ("P", "M", "adaptive")
    ]
    save("queries", rows)
    save(
        "query_summary",
        aggregate(
            rows, ["stage", "policy"], ["zero", "one", "two", "cost", "uniform_cost"]
        ),
    )
