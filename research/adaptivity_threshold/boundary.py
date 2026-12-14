"""Exhaust signed integer grids, including a separate unit-grid tie extension."""

from policies import Oracle, parameter_interval, near_boundary, recursive
from study import save


def test_scale(B, g, e, ties=False):
    if ties and g != 1:
        raise ValueError("ties require integer bins of width one")
    count = peak = total = old_peak = old_total = 0
    for x in range(-B, B + 1):
        for y in range(-B, B + 1):
            for z in range(max(-B, -e - x - y), min(B, e - x - y) + 1):
                v = (x, y, z)
                m = list(map(abs, v))
                ordered = sorted(m, reverse=True)
                if ordered[0] - ordered[1] < g and not ties:
                    continue
                new, old = Oracle(v), Oracle(v)
                assert m[recursive(new, B, g, e)] == ordered[0]
                assert m[near_boundary(old, B, g, e)] == ordered[0]
                total += len(new.log)
                old_total += len(old.log)
                peak = max(peak, len(new.log))
                old_peak = max(old_peak, len(old.log))
                count += 1
    K = B // g
    lower, upper = parameter_interval(B, g, e)
    assert lower <= peak <= upper
    assert old_peak <= max(6, 3 + (K - 1).bit_length())
    return dict(
        B=B,
        gamma=g,
        epsilon=e,
        grid_ties=int(ties),
        worlds=count,
        lower=lower,
        proved_upper=upper,
        maximum=peak,
        mean=round(total / count, 6),
        screen_max=old_peak,
        screen_mean=round(old_total / count, 6),
        generic=2 * K.bit_length() + 1,
    )


if __name__ == "__main__":
    save(
        "boundary.csv",
        (
            test_scale(*case)
            for case in [
                (4, 1, 1),
                (5, 1, 1),
                (8, 1, 1),
                (10, 1, 1),
                (20, 2, 3),
                (40, 4, 5),
                (42, 4, 5),
                (20, 1, 1),
                (21, 1, 1),
                (21, 1, 1, True),
                (16, 1, 1),
                (32, 1, 1),
                (41, 1, 1),
                (42, 1, 1),
                (64, 1, 1),
                (82, 1, 1),
                (83, 1, 1),
                (84, 1, 1),
                (85, 1, 1),
                (86, 1, 1),
                (100, 1, 1),
                (100, 1, 1, True),
                (113, 1, 1),
                (114, 1, 1),
                (128, 1, 1),
                (128, 1, 1, True),
                (129, 1, 1),
                (156, 1, 1),
                (170, 1, 1),
                (50, 2, 3),
                (50, 3, 5),
                (50, 5, 9),
                (201, 2, 3),
                (255, 2, 3),
            ]
        ),
    )
