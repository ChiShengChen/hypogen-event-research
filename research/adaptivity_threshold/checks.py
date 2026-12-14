"""Independent checks of constructions and generated artifacts."""

import csv
from itertools import product
from pathlib import Path
import pytest
from policies import (
    Query,
    Oracle,
    bounds,
    fixed,
    binary,
    witnesses,
    low_cost,
    near_boundary,
    parallel,
    noisy_walk,
    noisy_fixed,
    refine,
)
from exact import solve
from study import domains, replay, summary, scaling


def read(name):
    with Path("results", name + ".csv").open() as f:
        return list(csv.DictReader(f))


def str_rows(rows):
    return [{k: str(v) for k, v in r.items()} for r in rows]


def test_exact():
    for row in read("optima"):
        a, b, c, d, *expected = [int(x) if x else None for x in row.values()]
        assert tuple(expected) == solve(a, b, c, d)
    assert str_rows(domains()) == read("checks")


@pytest.mark.parametrize("n", [3, 4, 5, 8])
def test_swaps_and_chain(n):
    for e in (0, 2):
        for K in [3, 16, 100]:
            chain = []
            for t, i, j, x, y in witnesses(n, K, 2, e):
                for z, idx in ((x, i), (y, j)):
                    assert abs(sum(z)) <= e
                    assert max(map(abs, z)) <= K * 2
                    assert (
                        abs(z[idx]) - max(abs(v) for l, v in enumerate(z) if l != idx)
                        >= 2
                    )
                    assert fixed(Oracle(z), n, K, 2) == idx
                    assert binary(Oracle(z), n, K, 2) == idx
                if (i, j) == (0, 1):
                    chain.append(x if t % 2 else y)
            assert len(chain) == (K if e else K // 2 if n >= 4 else 0)
            for c in zip(*chain):
                assert list(c) in (sorted(c), sorted(c, reverse=True))
                assert list(map(abs, c)) == sorted(map(abs, c))


def test_low_bound_and_empty():
    assert bounds(3, 10, 4, 1) == (2, 2, 2, 2)
    assert bounds(3, 11, 4, 1) == (3, 3, 3, 3)
    with pytest.raises(ValueError):
        low_cost(Oracle((0, 0, 0)), 6, 4, 1)
    with pytest.raises(ValueError):
        near_boundary(Oracle((0, 0, 0)), 10, 2, 4)


def test_continuous_by_rescaling():
    # Fractional positions relative to bin boundaries, including nonintegral B/g.
    for x in product(range(-11, 12), repeat=3):
        a, b, _ = sorted(map(abs, x), reverse=True)
        if abs(sum(x)) > 5 or a - b < 3:
            continue
        assert abs(x[near_boundary(Oracle(x), 11, 3, 5)]) == a
        assert abs(x[fixed(Oracle(x), 3, 3, 3)]) == a


def test_integer_ties_and_safe_abort():
    for x in product(range(-7, 8), repeat=3):
        for fn in [
            lambda a: refine(a, 3, 7, abs(sum(x)))[0],
            lambda a: binary(a, 3, 7),
            lambda a: fixed(a, 3, 7),
        ]:
            assert abs(x[fn(Oracle(x))]) == max(map(abs, x))
        if abs(sum(x)) <= 1:
            assert abs(x[near_boundary(Oracle(x), 7, 1, 1)]) == max(map(abs, x))


def test_all_data():
    rows = list(replay())
    assert str_rows(rows) == read("replay")
    assert str_rows(summary(rows)) == read("tasks")
    assert str_rows(scaling()) == read("scaling")


def test_batch_and_clean_walk():
    for k in (2, 3, 5, 16, 31):
        for h in range(k + 1):
            v = (h, k - h, 0)
            for rounds in [1, 2, 3]:
                o = Oracle(v)
                y, batches = parallel(o, 3, k, rounds)
                assert v[y] == max(v)
                assert len(batches) <= rounds
                assert [q for row in batches for q in row] == [q for q, _ in o.log]
            assert v[noisy_walk(Oracle(v), 3, k, 10)] == max(v)
            assert v[noisy_fixed(Oracle(v), 3, k, 1)] == max(v)


def test_copy_channel():
    d = read("noise")
    for k in ["16", "64", "256"]:
        hit = {
            r["method"]: r["hits"] for r in d if r["K"] == k and r["noise"] == "copy"
        }
        assert hit["binary1"] == hit["binary3"]


def test_boundary():
    from boundary import test_scale

    for r in read("boundary"):
        assert str_rows([test_scale(*map(int, list(r.values())[:4]))])[0] == r


def test_combined_policy():
    from policies import identify
    from exact import worlds

    for n, B, g, e in (
        (3, 8, 1, 1),
        (3, 8, 3, 1),
        (3, 11, 2, 3),
        (3, 4, 3, 3),
        (4, 4, 1, 0),
        (4, 2, 1, 1),
    ):
        for x, i in worlds(n, B, g, e):
            for adapt in [True, False]:
                ask = Oracle(x)
                assert identify(ask, n, B, g, e, adapt) == i
                assert len(ask.log) <= bounds(n, B, g, e)[3 if adapt else 1]


def test_full_tree_certificates():
    from certificates import audits, windows

    assert str_rows(windows()) == read("windows")
    assert str_rows(audits()) == read("certificates")


def test_capacity_recurrences():
    from policies import (
        capacity,
        high_capacity,
        depth_interval,
        necessary_cap,
        geometric_capacity,
    )

    assert [high_capacity(i) for i in (3, 4)] == [2, 4]
    for d in range(5, 100):
        assert high_capacity(d) == high_capacity(d - 2) + (1 << (d - 2))
        assert capacity(d) == capacity(d - 2) + 1 + high_capacity(d - 1)
        assert (1 << (d - 1)) // 3 < capacity(d) <= (1 << d) // 3
    for d in range(6, 100):
        if d >= 7:
            assert necessary_cap(d) == necessary_cap(d - 2) + (1 << (d - 2))
            for equality in [True, False]:
                assert (
                    geometric_capacity(d, equality)
                    == geometric_capacity(d - 2, equality) + 3 * (1 << (d - 4)) - 1
                )
        assert (
            necessary_cap(d - 1)
            < geometric_capacity(d)
            <= geometric_capacity(d, True)
            <= necessary_cap(d)
        )
    for k in range(1, 5000):
        h = (3 * k - 1).bit_length()
        for equality in [True, False]:
            lo, hi = depth_interval(k, equality)
            assert h <= lo <= hi <= h + 1
            assert geometric_capacity(hi, equality) >= k
            assert necessary_cap(lo - 1) < k <= necessary_cap(lo)
    for d in range(6, 31, 2):
        k = (1 << d) // 3
        assert depth_interval(k) == (d + 1, d + 1)
    assert depth_interval(20) == (6, 6)
    assert depth_interval(10, True) == (5, 5)
    assert depth_interval(10) == (5, 6)
    assert depth_interval(84) == (8, 9)
    assert all(depth_interval(k) == (9, 9) for k in range(85, 128))
    assert depth_interval(128, True) == (9, 9)
    assert depth_interval(128) == depth_interval(129, True) == (9, 10)


def test_obstruction(tmp_path):
    from verify_obstruction import verify

    assert verify() == {1: 51798, 2: 8715, 3: 1194, 4: 132, 5: 12, 6: 1}
    data = Path("results/k21.proof").read_text()
    for corrupted in [
        data.replace("7 7 7 0 0 0", "0 0 0 0 0 0", 1),
        data[:90],
        data + "7 7 7 0 0 0\n",
    ]:
        path = tmp_path / "bad.proof"
        path.write_text(corrupted)
        with pytest.raises(ValueError):
            verify(path)


def test_unclipped_base_trees(tmp_path):
    import json
    from verify_bases import verify

    assert verify() == {5: 287, 9: 935, 10: 844, 20: 4697}
    data = json.loads(Path("results/base_trees.json").read_text())
    data["20"] = 0
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        verify(path)


def test_interval_verifier():
    from certificates import possible_loss

    ranges = [(a, b) for b in range(5) for a in range(b + 1)]
    for box in product(ranges, repeat=3):
        lo, hi = zip(*box)
        for radius in (1, 2):
            losses = []
            for x in product(*(range(a, b + 1) for a, b in box)):
                h, p, q = sorted(x, reverse=True)
                feasible = q <= 1 if h == p else -radius <= h - p - q <= radius + 1
                losses.append(feasible and x[0] < h)
            assert possible_loss(lo, hi, 0, radius) == any(losses)


def test_sparse_all_radii_and_guard():
    from policies import sparse, recursive, identify

    for x in product(range(-12, 13), repeat=3):
        hi, second, low = sorted(map(abs, x), reverse=True)
        if hi - second < 2 or low >= 2:
            continue
        ask = Oracle(x)
        assert abs(x[sparse(ask, 12, 2, 36)]) == hi
        assert len(ask.log) <= 5
    with pytest.raises(ValueError):
        recursive(Oracle((2, -1, 0)), 3, 1, 2)
    with pytest.raises(ValueError):
        sparse(Oracle((2, -1, 0)), 3, 1, 0)
    # The sparse rule needs a public promise. Never infer it from the hidden input.
    for x in product(range(-6, 7), repeat=3):
        hi, second, low = sorted(map(abs, x), reverse=True)
        if (
            hi > second
            and low
            and abs(sum(x)) <= 1
            and abs(x[sparse(Oracle(x), 6, 1, 1)]) < hi
        ):
            assert abs(x[identify(Oracle(x), 3, 6, 1, 1)]) == hi
            break
    else:
        pytest.fail("missing off-promise witness")
