"""Independent enumeration over arbitrary Boolean encodings on small integer grids."""

from itertools import product
import numpy as np
from research.noisy_disclosure import View, fit
from research.noisy_closed import closed
from research.noisy_study import external, ROOT, save, stat, evaluate


def brute(x):
    n = x.limit
    data = [
        (u, v) for u, v in product(range(-n, n + 1), repeat=2) if x.lo <= u + v <= x.hi
    ]
    a, d = np.array(data).T
    mag = np.column_stack([a * 0 + x.b, abs(a), abs(d)])
    labels = mag == mag.max(axis=1)[:, None]
    tuples = list(product((0, 1), repeat=2 * n + 1))
    bits = np.array(tuples, dtype=np.int8)[:, a + n]
    choices = np.array(list(product(range(3), repeat=2)))
    idx = np.arange(len(a))
    clean = labels[idx, choices[:, bits]].reshape(-1, len(a)).astype(np.int8)
    flip = labels[idx, choices[:, 1 - bits]].reshape(-1, len(a)).astype(np.int8)
    base = labels[idx, (abs(a) >= x.b).astype(int)].astype(np.int8)
    rev = labels[idx, (abs(a) < x.b).astype(int)].astype(np.int8)
    ok = ((clean >= base) & (clean + flip >= base + rev)).all(axis=1)
    # No-loss check of the O(1) expression, independent of any utility prior.
    r = closed(x)
    pick = np.array([r.yes if r.reply(int(u)) else r.no for u in a])
    alt = np.array([r.no if r.reply(int(u)) else r.yes for u in a])
    cs = labels[idx, pick].astype(np.int8)
    fs = labels[idx, alt].astype(np.int8)
    assert np.all((cs >= base) & (cs + fs >= base + rev)), x
    # Check every exchangeable prior by its vertices: equally weighted swapped worlds.
    swap = np.array([data.index((v, u)) for u, v in data])
    for policies, explicit in ((clean[ok], cs), ((clean + flip)[ok], cs + fs)):
        assert ((policies + policies[:, swap]) <= explicit + explicit[swap]).all(), x
    plans = fit(x, None, (0, 0.1, 0.5))
    assert plans[0].certainty[1] == bool(clean.all(axis=1).any()), x
    for e, z in plans.items():
        values = ((1 - e) * clean + e * flip).mean(axis=1)
        assert abs(values.max() - z.objective["arbitrary_a"]) < 1e-10, x
        assert abs(values[ok].max() - z.objective["safe"]) < 1e-10, x
        assert abs(values[ok].max() - ((1 - e) * cs + e * fs).mean()) < 1e-10, x
    return len(clean), int(ok.sum()), len(data)


def check(n):
    boxes = [
        View(b, l, u, n)
        for b in range(n + 2)
        for l in range(-2 * n, 2 * n + 1)
        for u in range(l, 2 * n + 1)
    ]
    results = [brute(x) for x in boxes]
    sums = np.sum(results, axis=0)
    return dict(
        radius=n,
        interval_views=len(boxes),
        policies=sums[0],
        admissible=sums[1],
        states=sums[2],
    )


def widths():
    for radius in (0, 1, 2, 3, 5):
        records = [dict(r, eps=radius) for r in external()]
        examples_out = evaluate(records, 2, (0.1,))
        v = stat("all", examples_out)
        yield dict(
            radius=radius,
            masks=len(examples_out) // 2,
            exact_cut=sum(r["exact_cut"] for r in examples_out) // 2,
            exact_a=sum(r["exact_a"] for r in examples_out) // 2,
            exact_full=sum(r["exact_full"] for r in examples_out) // 2,
            disjoint=sum(r["w_a"] != "" for r in examples_out) // 2,
            **{
                k: v[k]
                for k in ["fixed", "previous", "safe", "free", "ignore_noise", "skip"]
            }
        )


if __name__ == "__main__":
    z = [check(n) for n in (1, 2, 3)]
    print(z, flush=True)
    save(ROOT / "exhaustive.csv", z)
    w = list(widths())
    print(w)
    save(ROOT / "widths.csv", w)
