"""Paired historical replay. The model is fit from a View, labels are used only for scoring."""

from itertools import combinations
import csv
from collections import defaultdict
from pathlib import Path
import numpy as np
from research.noisy_disclosure import View, fit, RATES
from research.magnitude_bound import cohorts
from research.decision_utility import save
from research.revenue_identification import leaders

ROOT = Path("docs/experiments/noisy-disclosure")
SOURCE = Path("benchmarks/noisy_disclosure.csv")
KEYS = "PVMF"
METHODS = ("fixed", "previous", "safe", "free", "ignore_noise", "recode", "skip")
SEED = 20261217


def external():
    with SOURCE.open() as f:
        raw = list(csv.DictReader(f))
    if (
        len(raw) != 48
        or len({(r["issuer"], r["year"], r["region"]) for r in raw}) != 48
    ):
        raise ValueError("duplicate or missing region/year")
    for r in raw:
        y = {k: int(r[k]) for k in KEYS}
        if (
            abs(sum(y.values()) - int(r["total"])) > 1
            or max(map(abs, y.values())) > 100
        ):
            raise ValueError(r)
        yield dict(
            id=r["id"],
            issuer=r["issuer"],
            year=r["year"],
            y=y,
            total=int(r["total"]),
            scale=1,
            eps=1,
        )


def archive():
    for g, r in cohorts():
        yield (
            dict(**r, year="old", archive=g)
            if "year" not in r
            else dict(**r, archive=g)
        )


def mask(total, eps, visible, scale):
    if len(visible) != 2:
        raise ValueError(visible)
    b = max(map(abs, visible))
    s = total - sum(visible)
    return View(b, s - eps, s + eps, 100 * scale, scale)


def examples(records):
    for r in records:
        for a, d in combinations(KEYS, 2):
            vis = [r["y"][k] for k in KEYS if k not in {a, d}]
            x = mask(r["total"], r["eps"], vis, r["scale"])
            for i, j in ((a, d), (d, a)):
                yield r, a + d, i, j, x


def evaluate(records, sigma=2, rates=RATES):
    rows = []
    for r, pair, i, j, x in examples(records):
        # Fit uses exactly the same visible view in either query orientation.
        plans = fit(x, sigma, rates)
        y = r["y"]
        h = leaders(y)
        a, d = y[i], y[j]
        if not (x.lo <= a + d <= x.hi and max(abs(a), abs(d)) <= x.limit):
            raise ValueError(r)
        peaks = (x.b, abs(a), abs(d))
        good = {k for k, v in enumerate(peaks) if v == max(peaks)}
        certainty = plans[rates[0]].certainty
        witness = certainty[3] or ("", "", "")
        meta = dict(
            id=r["id"],
            issuer=r.get("issuer", "archive"),
            year=r["year"],
            cohort=r.get("archive", "external"),
            pair=pair,
            A=i,
            D=j,
            B=x.b,
            lo=x.lo,
            hi=x.hi,
            scale=x.scale,
            actual=h,
            location="tie" if len(h) > 1 else ("hidden" if h in pair else "visible"),
            opposite=int(a * d < 0),
            exact_cut=int(certainty[0]),
            exact_a=int(certainty[1]),
            exact_full=int(certainty[2]),
            w_a=witness[0],
            w_d1=witness[1],
            w_d2=witness[2],
        )
        for eta, p in plans.items():
            scores = {k: rule.credit(a, good, eta) for k, rule in p.rules.items()}
            if min(scores["safe"], scores["previous"]) < scores["fixed"] - 1.0e-10:
                raise ValueError("no-loss constraint violated")
            row = dict(**meta, eta=eta, **scores)
            row.update({"prior_" + k: round(v, 10) for k, v in p.objective.items()})
            row.update({"rule_" + k: rule.text() for k, rule in p.rules.items()})
            rows.append(row)
    return rows


def stat(label, rows):
    means = [*METHODS] + [k for k in rows[0] if k.startswith("prior_")]
    avg = {k: round(sum(t[k] for t in rows) / len(rows), 9) for k in means}
    return dict(
        group=label,
        eta=rows[0]["eta"],
        sources=len({r["id"] for r in rows}),
        masks=len({(r["id"], r["pair"]) for r in rows}),
        ordered=len(rows),
        **avg,
        delta_pp=round(100 * sum(t["safe"] - t["fixed"] for t in rows) / len(rows), 8),
        safe_changes=sum(t["rule_safe"] != t["rule_fixed"] for t in rows),
        no_query_free=sum(t["rule_free"].startswith("skip") for t in rows),
        wins=sum(t["safe"] > t["fixed"] + 1e-10 for t in rows),
        losses=sum(t["safe"] < t["fixed"] - 1e-10 for t in rows)
    )


def blocks(rows):
    yield "all", rows
    for field in ("location", "opposite", "issuer", "year", "pair"):
        for v in sorted({r[field] for r in rows}):
            yield field + "_" + str(v), [r for r in rows if r[field] == v]


def bootstrap(rows):
    parts = defaultdict(list)
    for r in rows:
        parts[r["year"]].append(r["safe"] - r["fixed"])
    keys = sorted(parts)
    sizes = np.array([len(parts[k]) for k in keys])
    sums = np.array([sum(parts[k]) for k in keys])
    draws = np.random.default_rng(SEED).integers(len(keys), size=(10000, len(keys)))
    delta = 100 * sums[draws].sum(axis=1) / sizes[draws].sum(axis=1)
    return tuple(np.percentile(delta, [2.5, 97.5]))


def certify(rows):
    at = {}
    for r in rows:
        at[r["id"], r["pair"]] = r
    for group, part in blocks(list(at.values())):
        yield dict(
            group=group,
            masks=len(part),
            **{
                k: sum(r[k] for r in part)
                for k in ("exact_cut", "exact_a", "exact_full")
            },
            same_a_disjoint=sum(r["w_a"] != "" for r in part)
        )


def score():
    raw = list(external())
    full = evaluate(raw)
    parts = []
    main = [r for r in full if r["eta"] == 0.1]
    for e in RATES:
        selected = [r for r in full if r["eta"] == e]
        for g, t in blocks(selected):
            q = stat(g, t)
            q.update(low_pp="", high_pp="")
            if g == "all" and e == 0.1:
                lo, hi = bootstrap(t)
                q.update(low_pp=round(float(lo), 6), high_pp=round(float(hi), 6))
            parts.append(q)
    save(ROOT / "paired.csv", main)
    save(ROOT / "summary.csv", parts)
    save(ROOT / "identification.csv", list(certify(main)))
    save(
        ROOT / "noise.csv",
        [{k: r[k] for k in ("id", "pair", "A", "eta", *METHODS)} for r in full],
    )
    sens = [stat("sigma_2", main)]
    for sigma in (5, None):
        sens.append(
            stat(
                "uniform" if sigma is None else "sigma_5", evaluate(raw, sigma, (0.1,))
            )
        )
    save(ROOT / "sensitivity.csv", sens)
    archived = evaluate(list(archive()), 2, (0.1,))
    summaries = [stat("all", archived)]
    for v in sorted(set(r["cohort"] for r in archived)):
        summaries.append(stat(v, [r for r in archived if r["cohort"] == v]))
    save(ROOT / "archive.csv", summaries)
    print("Primary", parts[len(list(blocks(main))) * 2])
    print("support", next(certify(main)))
    print("archives", summaries[0])


if __name__ == "__main__":
    score()
