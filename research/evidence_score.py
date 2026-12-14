"""Offline scoring of the two-call evidence experiment."""

from collections import Counter
from itertools import combinations
import json
import numpy as np

from research.evidence_experiment import (
    ROOT,
    ARMS,
    KEYS,
    inputs,
    sources,
    validate,
    lookup,
    clue,
)
from research.evidence_queries import View, Test, support, allowed, summarize, win
from research.decision_utility import save

FIRMS = ("CL", "DOW", "KO", "PEP")
NBOOT = 10000
BOOTSEED = 20261222


def responses(reqs, filename="responses.jsonl"):
    results = {}
    usage = []
    for raw in (ROOT / filename).read_text().splitlines():
        z = json.loads(raw)
        k = z["key"]
        if k in results:
            raise ValueError("duplicated response " + k)
        results[k] = validate(z, k, reqs[k])
        stats = z["receipt"]
        usage.append(
            dict(
                key=k,
                method=k.rsplit("-", 1)[1],
                rows=len(results[k]),
                seconds=round(stats["seconds"], 4),
                **stats["usage"],
            )
        )
    if set(results) != set(reqs):
        raise ValueError("missing model outputs")
    return results, usage


def assess(x, view, test, actual, answer):
    yes = lookup(test, actual)
    keep = allowed(x, test, yes)
    worlds = x[keep]
    if not (worlds == actual).all(axis=1).any():
        raise ValueError("reported allocation failed the mask")
    detail = summarize(view, worlds)
    possible, certain, program = (detail[k] for k in ("possible", "certain", "program"))
    leaders = "".join(
        k for k, y in zip(KEYS, actual) if abs(y) == max(map(abs, actual))
    )
    top = answer["top"]
    claim = answer["guaranteed"]
    robust = top in certain
    assert set(leaders) <= set(possible) and set(certain) <= set(leaders)
    # A concrete, small counterexample disproves an unsupported guarantee.
    witness = []
    if not robust:
        conflicts = worlds[~win(worlds)[:, KEYS.index(top)]]
        witness = conflicts[np.argmin(abs(conflicts).max(axis=1))].tolist()
    # Exploratory audit: amend only logically decidable choices and claims.
    audited = top if robust or not certain else certain[0]
    assert not (top in leaders and audited not in leaders)
    return dict(
        test_factor=test.factor,
        absolute=int(test.absolute),
        threshold=test.threshold,
        yes=int(yes),
        actual=leaders,
        tie=int(len(leaders) > 1),
        **detail,
        top=top,
        hit=int(top in leaders),
        possible_top=int(top in possible),
        cover=int(bool(certain)),
        robust=int(robust),
        claim=int(claim),
        valid=int(claim and robust),
        unsupported=int(claim and not robust),
        counterexample=json.dumps(witness, separators=(",", ":")),
        program_hit=int(program in leaders),
        audited=audited,
        audited_hit=int(audited in leaders),
    )


def cases():
    design, reqs = inputs()
    answers, usage = responses(reqs)
    truth = {r["id"]: r["x"] for r in sources()}
    rows = []
    for g, items in design.items():
        firm, y = g.split("-")
        for q, z in items.items():
            v = View(**z["view"])
            actual = truth[z["id"]]
            x = support(v)
            baseline = None
            for a in ARMS:
                k = g + "-" + a
                test = Test(**z["tests"][a])
                recorded = json.loads(reqs[k]["prompt"].splitlines()[-1])[q]
                assert recorded == clue(v, test, lookup(test, actual))
                r = assess(x, v, test, actual, answers[k][q])
                if a == "first":
                    baseline = r["hit"]
                rows.append(
                    dict(
                        issuer=firm,
                        year=int(y),
                        id=z["id"],
                        query=q,
                        method=a,
                        scale=v.scale,
                        known=v.known,
                        value=v.value,
                        target=v.target,
                        center=v.center,
                        **r,
                        recovered=int(r["hit"] and not baseline),
                        broken=int(baseline and not r["hit"]),
                    )
                )
    return rows, usage


def ratio(u, v):
    return round(u / v, 8) if v else ""


def slices(rows):
    yield "all", rows
    for f in FIRMS:
        yield f, [r for r in rows if r["issuer"] == f]
    for n in (0, 1):
        yield ("tie" if n else "unique"), [r for r in rows if r["tie"] == n]


def totals(rows):
    keys = (
        "hit",
        "recovered",
        "broken",
        "cover",
        "robust",
        "claim",
        "valid",
        "unsupported",
        "possible_top",
        "program_hit",
        "audited_hit",
    )
    for label, rr in slices(rows):
        for arm in ARMS:
            sub = [r for r in rr if r["method"] == arm]
            z = {k: sum(r[k] for r in sub) for k in keys}
            yield dict(
                group=label,
                method=arm,
                n=len(sub),
                **z,
                accuracy=ratio(z["hit"], len(sub)),
                unsupported_per_claim=ratio(z["unsupported"], z["claim"]),
                valid_per_covered=ratio(z["valid"], z["cover"]),
            )


def macro(rows):
    for a in ARMS:
        z = [r for r in rows if r["method"] == a]

        def avg(k):
            return round(
                float(
                    np.mean(
                        [np.mean([r[k] for r in z if r["issuer"] == f]) for f in FIRMS]
                    )
                ),
                8,
            )

        yield dict(
            method=a,
            **{
                key: avg(key)
                for key in (
                    "hit",
                    "cover",
                    "robust",
                    "claim",
                    "unsupported",
                    "valid",
                    "program_hit",
                    "audited_hit",
                )
            },
        )


def comparison(rows):
    paired = {(r["id"], r["method"]): r for r in rows}
    source = [r for r in rows if r["method"] == "first"]
    rng = np.random.default_rng(BOOTSEED)
    draws = rng.integers(0, 6, (len(FIRMS), NBOOT, 6))
    for a, b in combinations(ARMS[::-1], 2):
        delta = {}
        for r in source:
            i = r["id"]
            delta[i] = paired[i, a]["hit"] - paired[i, b]["hit"]
        samples = []
        means = []
        for f, draw in zip(FIRMS, draws):
            sub = [r for r in source if r["issuer"] == f]
            nums = np.array(
                [
                    [delta[r["id"]] for r in sub if r["year"] == y]
                    for y in range(2020, 2026)
                ],
                dtype=object,
            )
            sums = np.array([sum(z) for z in nums])
            sizes = np.array([len(z) for z in nums])
            assert (sizes > 0).all()
            samples.append(sums[draw].sum(axis=1) / sizes[draw].sum(axis=1))
            means.append(sums.sum() / sizes.sum())
        mean = np.mean(means)
        low, high = np.quantile(np.mean(samples, axis=0), [0.025, 0.975])
        counts = Counter(delta.values())
        yield dict(
            a=a,
            b=b,
            n=len(source),
            better=counts[1],
            worse=counts[-1],
            same=counts[0],
            micro=round(sum(delta.values()) / len(delta), 8),
            macro=round(mean, 8),
            lo=round(low, 8),
            hi=round(high, 8),
            **{f: round(x, 8) for f, x in zip(FIRMS, means)},
            **{
                "without_" + f: round((4 * mean - x) / 3, 8)
                for f, x in zip(FIRMS, means)
            },
        )


def costs(usage):
    for arm in ARMS:
        subset = [z for z in usage if z["method"] == arm]
        counts = {
            k: sum(r[k] for r in subset)
            for k in (
                "input_tokens",
                "cached_input_tokens",
                "output_tokens",
                "reasoning_output_tokens",
            )
        }
        yield dict(
            method=arm,
            batches=len(subset),
            rows=sum(z["rows"] for z in subset),
            seconds=round(sum(z["seconds"] for z in subset), 3),
            median_seconds=round(float(np.median([z["seconds"] for z in subset])), 3),
            **counts,
        )


def run():
    data, usage = cases()
    for filename, rows in [
        ("decisions", data),
        ("summary", totals(data)),
        ("macro", macro(data)),
        ("paired", comparison(data)),
        ("usage", usage),
        ("costs", costs(usage)),
    ]:
        save(ROOT / (filename + ".csv"), list(rows))


if __name__ == "__main__":
    run()
