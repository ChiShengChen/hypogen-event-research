"""Pre-specified paired cost and raw EPS comparisons, clustered by issuer."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal as D
from random import Random
from statistics import mean

from research_app.risk_budget import tail_mean

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, fmt, old
from .data import BLOCKS, DEV, HERE
from .freeze import ARMS, frozen
from .outcomes import actual

PRICE = D(".01")
CONTROLS = ("v30", "veto", "higher", "free")


def records(panel):
    lock = frozen(panel)
    targets, source = actual(panel, lock)
    return unpack(lock, targets, source)


def unpack(lock, targets, source):
    result = []
    for key, row in checked(lock).items():
        arms = dict(row["arms"], free=dict(eps=row["free"], asks=[], rethink=None))
        y = targets.get(key)
        record = dict(
            key=key,
            cik=row["cik"],
            checks=row["checks"],
            asks={a: len(r["asks"]) for a, r in arms.items()},
            failed={a: sum(not ok for _, ok in r["asks"]) for a, r in arms.items()},
            paths={a: [d for d, _ in r["asks"]] for a, r in arms.items()},
            eps={a: D(r["eps"]) for a, r in arms.items()},
        )
        if y:
            record.update(
                actual=y.eps,
                end=y.end.isoformat(),
                loss={a: abs(v - y.eps) for a, v in record["eps"].items()},
            )
        result.append(record)
    return result, dict(forecasts=digest(lock), outcomes=source)


def arm_stats(rows, valid, arm):
    errors = [r["loss"][arm] for r in valid]
    attempts = sum(r["asks"][arm] for r in rows)
    harms = [max(D(0), r["loss"][arm] - r["loss"]["free"]) for r in valid]
    return dict(
        mae=fmt(mean(errors)),
        objective=fmt((sum(errors) + PRICE * attempts) / len(valid)),
        attempts=attempts,
        paid_cases=sum(r["asks"][arm] > 0 for r in rows),
        second=sum(r["asks"][arm] == 2 for r in rows),
        failed=sum(r["failed"][arm] for r in rows),
        unmatched_attempts=sum(r["asks"][arm] for r in rows if "loss" not in r),
        fields=dict(Counter(d for r in rows for d in r["paths"][arm])),
        worse_than_free=sum(h > 0 for h in harms),
        better_than_free=sum(r["loss"][arm] < r["loss"]["free"] for r in valid),
        largest_harm=fmt(max(harms)),
        worst_fifth=fmt(tail_mean([(h, D(1)) for h in harms])),
    )


def intervals(groups, *, seed=31):
    """A draw can contain firms without any outcomes. Include their costs and no denominator."""
    rng = Random(seed)
    clusters = [(float(err), reads, count) for err, reads, count in groups]
    raw, cost = [], []
    for _ in range(10000):
        errors, reads, counts = zip(*rng.choices(clusters, k=len(clusters)))
        n = sum(counts)
        if n:
            total = sum(errors)
            raw.append(total / n)
            cost.append((total + float(PRICE) * sum(reads)) / n)

    def bounds(values):
        values.sort()
        return [round(values[(len(values) * p - 1) // 1000], 8) for p in (25, 975)] if values else None

    return dict(draws=len(cost), mae=bounds(raw), objective=bounds(cost))


def compare(rows, control, *, treatment="v31", seed=31):
    groups = defaultdict(lambda: [D(0), 0, 0])
    names, differences = {}, []
    for r in rows:
        k = r["cik"]
        names[k] = r["key"].split("@")[0]
        group = groups[k]
        group[1] += r["asks"][treatment] - r["asks"][control]
        if "loss" in r:
            d = r["loss"][treatment] - r["loss"][control]
            differences.append(d)
            group[0] += d
            group[2] += 1
    n = len(differences)
    if not n:
        raise ValueError("No matched outcomes")
    errors = sum(differences)
    reads = sum(s[1] for s in groups.values())
    total = errors + PRICE * reads
    key = max(sorted(groups), key=lambda k: abs(groups[k][0] + PRICE * groups[k][1]))
    lost, attempts, count = groups[key]
    contribution = lost + PRICE * attempts
    return dict(
        better=sum(d < 0 for d in differences),
        same=differences.count(D(0)),
        worse=sum(d > 0 for d in differences),
        reads=reads,
        mae=fmt(errors / n),
        objective=fmt(total / n),
        ci95=intervals(groups.values(), seed=seed),
        influence=dict(
            issuer=names[key],
            cik=key,
            matched=count,
            sum_delta=fmt(contribution),
            omit_objective=fmt((total - contribution) / (n - count)) if n > count else None,
            omit_mae=fmt((errors - lost) / (n - count)) if n > count else None,
        ),
    )


def equal_cost(rows, control, *, treatment="v31"):
    """Randomize complete paths. Match attempts in expectation without selecting on loss."""
    counts = {a: sum(r["asks"][a] for r in rows) for a in (treatment, control)}
    high = max(counts, key=counts.get)
    low = control if high == treatment else treatment
    fraction = D(counts[low]) / counts[high] if counts[high] else D(1)
    losses = [r["loss"] for r in rows if "loss" in r]
    mix = mean(fraction * s[high] + (1 - fraction) * s["free"] for s in losses)
    pure = mean(s[low] for s in losses)
    return dict(
        mixed=high,
        probability=fmt(fraction),
        attempts=counts[low],
        mixed_mae=fmt(mix),
        other_mae=fmt(pure),
        **{treatment + "_minus_control": fmt(mix - pure if high == treatment else pure - mix)},
    )


def summarize(rows):
    valid = [r for r in rows if "loss" in r]
    if not valid or len({(r["cik"], r["end"]) for r in valid}) != len(valid):
        raise ValueError("Empty cohort or repeated target")
    return dict(
        eligible=len(rows),
        firms=len({r["cik"] for r in rows}),
        matched=len(valid),
        issuers=len({r["cik"] for r in valid}),
        blocked=sum(c["blocked"] for r in rows for c in r["checks"]),
        substituted=sum(c["changed"] for r in rows for c in r["checks"][: r["asks"]["v31"]]),
        changed_eps=sum(r["eps"]["v31"] != r["eps"]["v30"] for r in valid),
        arms={a: arm_stats(rows, valid, a) for a in ARMS},
        v31_minus={a: compare(rows, a) for a in CONTROLS},
        equal_attempts={a: equal_cost(rows, a) for a in CONTROLS if a != "free"},
    )


def report():
    panels, sources = {}, {}
    seen = set()
    for p in BLOCKS + DEV:
        panels[p], sources[p] = records(p)
        ciks = {r["cik"] for r in panels[p]}
        if ciks & seen:
            raise ValueError("Cross-panel issuer overlap")
        seen.update(ciks)
    studies = {"primary": BLOCKS, **{p: (p,) for p in BLOCKS}, "development": DEV, **{p: (p,) for p in DEV}}
    results = {s: summarize([r for p in names for r in panels[p]]) for s, names in studies.items()}
    return dict(price=str(PRICE), sources=sources, fingerprint=digest(results), cases=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = report()
    path = HERE / "summary.json"
    if args.write:
        persist(path, result)
    if result != old.read(path):
        raise ValueError("Changed evaluation")
    for name, r in checked(result).items():
        print(name, r["matched"], r["v31_minus"]["v30"])
