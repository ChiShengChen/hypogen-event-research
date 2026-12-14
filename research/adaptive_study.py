"""Finite replay and robustness checks for budgeted disclosure policies."""

from collections import defaultdict
from pathlib import Path
import numpy as np
from research.adaptive_disclosure import METHODS, Mass, optimize, describe, replay
from research.noisy_study import external, examples, save

ROOT = Path("docs/experiments/adaptive-disclosure")
COSTS = (0.02, 0, 0.01, 0.05, 0.1)
MAIN = "primary"
# hit, coverage, questions, net, probability of second, probability of switch, prior net
FIELDS = ["hit", "coverage", "questions", "net", "second", "other", "prior_net"]


def learn(x):
    mass = Mass(x)
    base = optimize(mass, 0.1, COSTS)
    for c, plans in base.items():
        yield MAIN if c == 0.02 else f"cost_{c}", plans, 0.1, c, None, False
    yield "shared_error", base[0.02], 0.1, 0.02, None, True
    for eta in (0, 0.2, 0.3):
        yield f"error_{eta}", optimize(mass, eta)[0.02], eta, 0.02, None, False
    yield "reject_0.8", optimize(mass, reject=0.8)[0.02], 0.1, 0.02, 0.8, False
    del mass
    for sigma in (5, None):
        yield "uniform" if sigma is None else "sigma_5", optimize(Mass(x, sigma))[
            0.02
        ], 0.1, 0.02, None, False


def groupings(cases):
    yield "all", list(range(len(cases)))
    for name in ["location", "issuer", "year", "zero"]:
        for key in sorted({r[name] for r in cases}):
            yield name + "_" + str(key), [
                i for i, r in enumerate(cases) if r[name] == key
            ]


def round9(x):
    return round(float(x), 9)


def summarize(name, group, k, z):
    means = z.mean(axis=0)
    return dict(
        setting=name,
        group=group,
        method=k,
        ordered=len(z),
        **dict(zip(FIELDS, map(round9, means))),
        accuracy_answered=round9(means[0] / means[1]) if means[1] > 0 else "",
    )


def case_meta(r, pair, i, j, x):
    h = r["y"]
    labels = "".join(k for k, v in h.items() if abs(v) == max(map(abs, h.values())))
    s = (x.lo + x.hi) // 2
    return dict(
        id=r["id"],
        issuer=r["issuer"],
        year=r["year"],
        pair=pair,
        A=i,
        D=j,
        B=x.b,
        s=s,
        zero=int(s == 0),
        a=h[i],
        d=h[j],
        truth=labels,
        location=(
            "tie" if len(labels) > 1 else "hidden" if labels in pair else "visible"
        ),
    )


def comparison(cases, main):
    groups = defaultdict(list)
    for i, r in enumerate(cases):
        groups[r["year"]].append(i)
    years = np.array([groups[y] for y in sorted(groups)])
    draws = np.random.default_rng(20261218).integers(
        len(years), size=(10000, len(years))
    )
    for baseline in METHODS[:-1]:
        dif = main["adaptive"] - main[baseline]
        for j in (0, 2, 3):
            delta = dif[:, j]
            avg = delta[years].mean(axis=1)
            lo, hi = np.percentile(avg[draws].mean(axis=1), [2.5, 97.5])
            yield dict(
                baseline=baseline,
                metric=FIELDS[j],
                delta=round9(delta.mean()),
                low=round9(lo),
                high=round9(hi),
                higher=int((delta > 1e-9).sum()),
                lower=int((delta < -1e-9).sum()),
                equal=int((abs(delta) <= 1e-9).sum()),
            )


def study():
    cases = []
    grouped = defaultdict(list)
    for r, pair, i, j, x in examples(external()):
        z = case_meta(r, pair, i, j, x)
        grouped[x].append(len(cases))
        cases.append(z)
    raw = defaultdict(lambda: {k: np.zeros((len(cases), len(FIELDS))) for k in METHODS})
    trees = []
    for count, (x, indices) in enumerate(grouped.items()):
        for setting, plans, e, c, reject, shared in learn(x):
            for name, p in plans.items():
                if setting in (MAIN, "reject_0.8"):
                    trees.append(
                        dict(
                            B=x.b,
                            s=(x.lo + x.hi) // 2,
                            setting=setting,
                            method=name,
                            first=describe(x, p.first),
                            no=describe(x, p.no),
                            yes=describe(x, p.yes),
                            leaves=p.leaves,
                            prior_net=round9(p.prior),
                            prior_questions=round9(p.prior_questions),
                        )
                    )
                for row in indices:
                    a, d = cases[row]["a"], cases[row]["d"]
                    vals = replay(x, p, a, d, e, c, reject, shared)
                    if shared:
                        vals[-1] = np.nan
                    raw[setting][name][row] = vals
        if count % 30 == 0:
            print(f"{count+1}/{len(grouped)}", flush=True)
    summary = []
    for setting, policies in raw.items():
        for g, ids in groupings(cases):
            if g != "all" and setting not in (MAIN, "reject_0.8"):
                continue
            for k, z in policies.items():
                record = summarize(setting, g, k, z[ids])
                if setting == "shared_error":
                    record["prior_net"] = ""
                summary.append(record)
    main = raw[MAIN]
    for i, r in enumerate(cases):
        for k, z in main.items():
            for j in (0, 2, 3):
                r[k + "_" + FIELDS[j]] = round9(z[i, j])
        for j in range(4):
            r["reject_" + FIELDS[j]] = round9(raw["reject_0.8"]["adaptive"][i, j])
    save(ROOT / "summary.csv", summary)
    save(ROOT / "cases.csv", cases)
    save(ROOT / "trees.csv", trees)
    save(ROOT / "comparisons.csv", list(comparison(cases, main)))


if __name__ == "__main__":
    study()
