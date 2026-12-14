"""Separate the score of the planner, an explicit Bayes decision, and the observed update."""

from collections import Counter, defaultdict
from statistics import mean
from math import log2
from itertools import combinations
import numpy as np

from research.decision_reveal import resolve
from research.decision_inputs import ROOT
from research.decision_utility import METHODS, save, proposals, select
from research.prior_probe import bit, KEYS, CUES
from research.prior_score import assess
from research.revenue_identification import leaders


def evaluate(items, picks, tables, cases, out):
    rows = []
    for r in picks:
        i, c, l = r["id"], r["cue"], r["letter"]
        case = cases[i]
        y = case["y"]
        task = items[i, c]["task"]
        b = max(abs(y["V"]), abs(y["F"]))
        ans = bit(r["question"], y["P"], y["M"], b)
        branch = tables[i][l]["yes" if ans else "no"]
        possible = "".join(branch["examples"])
        truth = leaders(y)
        assert set(truth) <= set(possible)
        result = out[i, c, l]
        final = assess(result, truth, possible)
        first = r["first"]
        ok = int(first in truth)
        act = branch["actions"]
        loc = branch["local_actions"]
        ties = r["co_optimal"]
        row = dict(
            **r,
            quarter=case["quarter"],
            issuer=case["issuer"],
            segment=case["segment"],
            actual=truth,
            initial_hit=ok,
            answer=int(ans),
            tied=int(len(ties) > 1),
            archive=result["archive"],
            receipt=result["receipt"],
            item=result["item"],
            uniform_action=act[0],
            local_action=loc[0],
            uniform_hit=int(act[0] in truth),
            local_hit=int(loc[0] in truth),
            uniform_tie_average=mean(int(k in truth) for k in act),
            local_tie_average=mean(int(k in truth) for k in loc),
            refuted=int(first not in possible),
            rescued=int(not ok and final["hit"]),
            harmed=int(ok and not final["hit"]),
            **final
        )
        assert row["hit"] == ok + row["rescued"] - row["harmed"]
        rows.append(row)
    return rows


def split(rows):
    groups = defaultdict(list)
    for r in rows:
        labels = ["all", r["cue"], r["quarter"], r["issuer"]]
        if not r["initial_hit"]:
            labels.append("initial_error")
        if r["cue"] == r["first"] and not r["initial_hit"]:
            labels.append("followed_wrong")
        for label in labels:
            groups[r["source"], label, r["policy"]].append(r)
    return groups


def summary(rows):
    out = []
    for (source, name, m), s in split(rows).items():
        out.append(
            dict(
                source=source,
                group=name,
                policy=m,
                n=len(s),
                cases=len({r["id"] for r in s}),
                **{
                    k: sum(r[k] for r in s)
                    for k in (
                        "initial_hit",
                        "hit",
                        "rescued",
                        "harmed",
                        "refuted",
                        "tied",
                        "uniform_hit",
                        "local_hit",
                        "exact",
                        "inconsistent",
                        "impossible",
                    )
                },
                **{
                    k: mean(r[k] for r in s)
                    for k in (
                        "confidence",
                        "brier",
                        "decision",
                        "local",
                        "no_query",
                        "local_no_query",
                        "falsify",
                        "information",
                        "uniform_tie_average",
                        "local_tie_average",
                    )
                },
                gain=mean(r["decision"] - r["no_query"] for r in s)
            )
        )
    return out


def paired(rows):
    groups = split(rows)
    out = []
    for src in ("original", "auto"):
        qs = sorted({r["quarter"] for r in rows if r["source"] == src})
        draws = np.random.default_rng(20261214).multinomial(
            len(qs), np.full(len(qs), 1 / len(qs)), 10000
        )
        for name in ("all", "none", "P", "M", "followed_wrong"):
            index = {
                m: {(r["id"], r["cue"]): r for r in groups[src, name, m]}
                for m in METHODS
            }
            if not index["astra"]:
                continue
            for a, b in combinations(
                ("decision", "local", "information", "falsify", "astra"), 2
            ):
                assert index[a].keys() == index[b].keys()
                pairs = [(p, index[b][k]) for k, p in index[a].items()]
                count = np.array([sum(p["quarter"] == q for p, _ in pairs) for q in qs])
                num = np.array(
                    [
                        sum(p["hit"] - v["hit"] for p, v in pairs if p["quarter"] == q)
                        for q in qs
                    ]
                )
                dn = draws @ count
                ok = dn > 0
                lo, hi = np.percentile((draws @ num)[ok] / dn[ok], [2.5, 97.5])
                out.append(
                    dict(
                        source=src,
                        group=name,
                        a=a,
                        b=b,
                        n=len(pairs),
                        same_question=sum(p["letter"] == v["letter"] for p, v in pairs),
                        wins=sum(p["hit"] > v["hit"] for p, v in pairs),
                        losses=sum(p["hit"] < v["hit"] for p, v in pairs),
                        change=num.sum() / len(pairs),
                        lo=lo,
                        hi=hi,
                        draws=int(ok.sum()),
                    )
                )
    return out


def branch_result(o, c):
    y = c["y"]
    return o[
        (
            "yes"
            if bit(o["question"], y["P"], y["M"], max(abs(y["V"]), abs(y["F"])))
            else "no"
        )
    ]


def sensitivity(items, cases, tables, out):
    """No new model answers in sensitivity analyses. All six branch decisions can be scored analytically."""
    rows = []
    for src, bounds in [("original", [7, 8, 10, 15]), ("auto", [19, 20, 25, 35])]:
        ids = [i for (i, c), v in items.items() if c == "none" and v["source"] == src]
        for bound in bounds:
            v = []
            for i in ids:
                task = items[i, "none"]["task"]
                case = cases[i]
                k = bound * case["scale"]
                assert max(map(abs, case["y"].values())) <= k
                new = dict(task, bridge=dict(task["bridge"], P=[-k, k], M=[-k, k]))
                t = proposals(new, case["scale"])
                for cue in CUES:
                    item = items[i, cue]
                    first = item["first"]["top"]
                    native = item["native"]
                    base = select(tables[i], first, native)[0]
                    choices, ties, _ = select(t, first, native)
                    for method, l in choices.items():
                        o = t[l]
                        match = int(l == base[method])
                        key = "local_actions" if method == "local" else "actions"
                        y = leaders(case["y"])

                        def hit(l):
                            return int(branch_result(t[l], case)[key][0] in y)

                        eq = ties[method] or l
                        v.append(
                            (
                                method,
                                match,
                                hit(l),
                                mean(hit(p) for p in eq),
                                o["decision"],
                                len(eq),
                            )
                        )
            for m in METHODS:
                s = [row for row in v if row[0] == m]
                rows.append(
                    dict(
                        source=src,
                        bound=bound,
                        policy=m,
                        n=len(s),
                        same_as_core=sum(r[1] for r in s),
                        decoder_hits=sum(r[2] for r in s),
                        uniform_over_optimal_questions=mean(r[3] for r in s),
                        uniform_theoretical=mean(r[4] for r in s),
                        mean_ties=mean(r[5] for r in s),
                    )
                )
    return rows


def run():
    batch = resolve()
    rows = evaluate(*batch)
    save(ROOT / "outcomes.csv", rows)
    save(ROOT / "summary.csv", summary(rows))
    save(ROOT / "paired.csv", paired(rows))
    items, _, tables, cases, out = batch
    save(ROOT / "bounds.csv", sensitivity(items, cases, tables, out))
    for r in summary(rows):
        if r["group"] == "all":
            print(
                r["source"],
                r["policy"],
                r["n"],
                r["hit"],
                r["uniform_hit"],
                r["decision"],
            )


if __name__ == "__main__":
    run()
