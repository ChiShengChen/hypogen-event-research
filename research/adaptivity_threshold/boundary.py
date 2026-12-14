"""Boundary checks on integer triples. z is generated from the residual sum."""

from policies import Oracle, near_boundary
from study import save


def test_scale(B, g, e, ties=False):
    count, depth, total = 0, 0, 0
    for x in range(-B, B + 1):
        for y in range(-B, B + 1):
            for z in range(max(-B, -e - x - y), min(B, e - x - y) + 1):
                v = (x, y, z)
                m = list(map(abs, v))
                ordered = sorted(m, reverse=True)
                if ordered[0] - ordered[1] < g and not ties:
                    continue
                o = Oracle(v)
                pred = near_boundary(o, B, g, e)
                assert m[pred] == ordered[0]
                total += len(o.log)
                depth = max(depth, len(o.log))
                count += 1
    K = B // g
    upper = max(6, 3 + (K - 1).bit_length())
    assert depth <= upper
    return dict(
        B=B,
        gamma=g,
        epsilon=e,
        grid_ties=int(ties),
        worlds=count,
        maximum=depth,
        mean=round(total / count, 6),
        proved_upper=upper,
        lower=(2 * K).bit_length(),
        generic=2 * K.bit_length() + 1,
    )


if __name__ == "__main__":
    save(
        "boundary.csv",
        (
            test_scale(*case)
            for case in [
                (4, 1, 1),
                (8, 1, 1),
                (16, 1, 1),
                (32, 1, 1),
                (64, 1, 1),
                (100, 1, 1),
                (100, 1, 1, True),
                (50, 2, 3),
                (50, 3, 5),
                (50, 5, 9),
            ]
        ),
    )
