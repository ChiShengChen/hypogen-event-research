"""Small regression tests independent of full reruns."""

from study import scan, features, joint, backup, generate, read
from audit import solve
import numpy as np
from itertools import product
import csv


def test_parity():
    for mode in [0, 1]:
        x = np.array(
            [
                [4 * y, 4 * (1 - y), u, v]
                for y, u, v in product((0, 1), repeat=3)
                if not mode or y == u ^ v
            ]
        )
        t, b, Q, L, Y = scan(x, 0.2)
        sel = [8, 12]
        o = t, b[:, sel], Q[:, sel], L[:, sel], Y
        f = features(t, o[1], 0.06, 0.2, 0.8)
        vals = backup(t, o[1], joint(o, 0.2, 0.8), 0.06)
        if not mode:
            ref = f
        assert np.allclose(list(ref.values()), list(f.values()))
        assert np.isclose(vals[3] - vals[2], mode * 0.216)
        assert vals[3] - vals[2] <= f["boundgap"] + 1e-11


def test_independent_solver():
    for n in (3, 7):
        x, A, y = generate(1, n, 15)
        x = x[(abs(x @ A.T - y[0]) <= 3).all(1)]
        for e, r, c in product([0.1, 0.2], [0, 0.8], [0.02, 0.1]):
            o = scan(x, e)
            j = joint(o, e, r)
            assert np.allclose(j.sum((0, 1)), o[0])
            v = backup(*o[:2], j, c)
            assert np.allclose(solve(x, e, r, c), np.array(v)[[0, 1, 2, 3, 4, 5, 7, 8]])
            assert v[3] + 1e-10 >= v[2]


def test_splits():
    seen = set()
    for f in ("train", "test", "replication", "challenge"):
        with np.load(f + ".npz") as b:
            for k in b.files:
                if k.startswith("x"):
                    for x in b[k]:
                        assert x.tobytes() not in seen
                        seen.add(x.tobytes())
    assert len(seen) == 1000


def test_selection():
    a = np.loadtxt("regimes.csv", delimiter=",", skiprows=1)
    names = "myopic deep v1 confidence channel tree".split()
    with open("lookup.csv") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 18
    assert [r["six_policy"] for r in rows] == [names[i] for i in a[:, 3:9].argmax(1)]
    assert [r["two_policy"] for r in rows] == [names[i] for i in a[:, 3:5].argmax(1)]
    for j, k in enumerate(("proposed", "six", "two", "myopic")):
        assert np.isclose(
            np.mean([float(r[k]) for r in rows]),
            np.loadtxt("challenge_summary.csv", skiprows=1, delimiter=",")[j, 0],
        )


def test_fee():
    a, _ = read("test")
    pred = np.loadtxt("predictions.csv", skiprows=1, delimiter=",")
    score = (
        a[:, -9] + (pred[:, 1::2] > 0.01).mean(1) * (a[:, -1] - 0.01) - 0.001
    ).mean()
    assert np.isclose(score, 0.6584130651808491)
