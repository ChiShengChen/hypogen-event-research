"""Distribution-independent depth control for arbitrary bounded integer vectors.

Measurements test a single magnitude against an integer. Ties accept any maximum.
Only the final evaluation wrapper has access to the test vector.
"""

from collections import defaultdict
import csv
import hashlib
from pathlib import Path
from statistics import mean

from experiments import write


def stop(lo, hi):
    i = max(range(len(lo)), key=lo.__getitem__)
    return i if all(j == i or hi[j] <= lo[i] for j in range(len(lo))) else None


def limit(lo, hi):
    if stop(lo, hi) is not None:
        return 0
    m = max(lo)
    c = [max(0, u - m).bit_length() for u in hi]
    return 1 + sum(c) - max(c)


def children(lo, hi, j, t):
    if not lo[j] < t <= hi[j]:
        raise ValueError("illegal split")
    return ((lo, hi[:j] + (t - 1,) + hi[j + 1 :]), (lo[:j] + (t,) + lo[j + 1 :], hi))


def fallback(lo, hi):
    m = max(lo)
    # Leave one most expensive coordinate for the last comparison.
    order = sorted(range(len(lo)), key=hi.__getitem__, reverse=True)
    if hi[order[1]] <= m:
        return order[0], m + 1
    j = order[1]
    return j, (m + hi[j] + 1) // 2


def proposals(lo, hi, rows):
    m = max(lo)
    for j, top in enumerate(hi):
        if top <= m:
            continue
        cuts = {m + 1, top, (m + top + 1) // 2}
        step = 1
        while step < top - m:
            cuts.update((m + step, top - step + 1))
            step *= 2
        values = sorted(x[j] for x in rows)
        if values:
            for q in range(1, 8):
                cut = values[len(values) * q // 8]
                cuts.update((cut, cut + 1))
        for cut in sorted(cuts):
            if m < cut <= top:
                yield j, cut


class Guard:
    """Compile the empirical tree on training rows. Empty branches use fallback."""

    def __init__(self, n, K, train=(), extra=0):
        self.root = ((0,) * n, (K,) * n)
        self.cap = limit(*self.root) + extra
        self.tree = {}
        self.build(*self.root, self.cap, train)

    def build(self, lo, hi, budget, rows):
        if not rows or not limit(lo, hi):
            return
        best = None
        for j, t in proposals(lo, hi, rows):
            kids = children(lo, hi, j, t)
            d0, d1 = [limit(*child) for child in kids]
            if max(d0, d1) >= budget:
                continue
            high = sum(x[j] >= t for x in rows)
            # One pseudo-observation on each branch. Prefer balanced cuts
            # in case of equal predicted continuation bounds.
            key = (
                (high + 1) * d1 + (len(rows) - high + 1) * d0,
                abs(2 * high - len(rows)),
                j,
                t,
            )
            if best is None or key < best:
                best = key
        if best is None:
            raise AssertionError("missing fallback cut")
        j, t = best[2:]
        self.tree[(lo, hi)] = j, t
        for a, kid in enumerate(children(lo, hi, j, t)):
            self.build(*kid, budget - 1, [x for x in rows if (x[j] >= t) == bool(a)])

    def predict(self, ask):
        lo, hi = self.root
        budget = self.cap
        while stop(lo, hi) is None:
            q = self.tree.get((lo, hi))
            if q is None:
                q = fallback(lo, hi)
            states = children(lo, hi, *q)
            if any(limit(*state) >= budget for state in states):
                raise AssertionError("unsafe split")
            lo, hi = states[int(ask(*q))]
            budget -= 1
        return stop(lo, hi)


def query_cost(model, x):
    cost = 0

    def ask(i, t):
        nonlocal cost
        cost += 1
        return x[i] >= t

    y = model.predict(ask)
    if cost > model.cap or x[y] != max(x):
        raise AssertionError((x, cost, y, model.cap))
    return cost


def checked_rows(path, sha):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError(f"unrecognized data version {path}")
    return list(csv.DictReader(raw.decode().splitlines()))


def replay():
    tickers = {}
    for name, path, sha in (
        (
            "PVF",
            "evidence_transfer.csv",
            "47c52a32b5459880d478674f54a09bc66f14791854172d799c7513e2232cc559",
        ),
        (
            "PVMF",
            "noisy_disclosure.csv",
            "2b872acfac936abe9d5cff2acec3a4b60cdbbf47009fa6de27ff8e560653a574",
        ),
    ):
        tickers[name] = [
            int(r["year"])
            for r in checked_rows(Path("../../../benchmarks") / path, sha)
        ]
    data = defaultdict(list)
    rows = checked_rows(
        Path("../../adaptivity_threshold/results/replay.csv"),
        "c375c36758e3f14b2ff72f4f596b514604ab4742ae7293a07396b1173da59a3b",
    )
    for row in rows:
        name = row["dataset"]
        idx = int(row["row"])
        x = tuple(map(int, row["vector"].split()))
        ordered = sorted(map(abs, x), reverse=True)
        eligible = ordered[2] == 0 and abs(sum(x)) <= 1 and ordered[0] > ordered[1]
        if name in tickers:
            yr = tickers[name][idx]
            split = "fit" if yr < 2024 else "validate" if yr == 2024 else "test"
        else:
            split = "fit" if idx < 1078 else "validate" if idx < 1437 else "test"
        data[name].append(
            (
                split,
                idx,
                tuple(map(abs, x)),
                int(row["B"]),
                int(row["binary_cost"]),
                int(row["refine_cost"]),
                eligible,
            )
        )
    report, details = [], []
    for name, rows in data.items():
        train = [r[2] for r in rows if r[0] == "fit"]
        n = len(train[0])
        K = rows[0][3]
        models = {
            "analytic": Guard(n, K),
            "learned": Guard(n, K, train),
            "extra": Guard(n, K, train, 1),
        }
        val = [r[2] for r in rows if r[0] == "validate"]
        pick = min(models, key=lambda k: mean(query_cost(models[k], x) for x in val))
        out = []
        for subset, idx, x, B, binary, refine, ok in rows:
            if subset != "test":
                continue
            assert B == K and max(x) <= K
            score = {k: query_cost(m, x) for k, m in models.items()}
            out.append(
                dict(
                    dataset=name,
                    row=idx,
                    in_sparse_model=int(ok),
                    binary=binary,
                    refine=refine,
                    **score,
                    selected=score[pick],
                )
            )
        report.append(
            dict(
                dataset=name,
                all_rows=len(rows),
                sparse_rows=sum(r[-1] for r in rows),
                train=len(train),
                validation=len(val),
                test=len(out),
                chosen=pick,
                cap=models[pick].cap,
                peak=max(r["selected"] for r in out),
                **{
                    k: mean(r[k] for r in out)
                    for k in (
                        "binary",
                        "refine",
                        "analytic",
                        "learned",
                        "extra",
                        "selected",
                    )
                },
            )
        )
        details += out
    write("replay_summary", report)
    write("replay_costs", details)


if __name__ == "__main__":
    replay()
