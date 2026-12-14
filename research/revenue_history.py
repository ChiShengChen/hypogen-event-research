"""Exploratory stress test. Earlier same-segment extrema are not guaranteed bounds."""

from collections import defaultdict
from fractions import Fraction
from math import ceil, floor
from research.revenue_panel import panel, packet, STAGES
from research.revenue_identification import solve, leaders, compatible, save, aggregate


def windows():
    series = defaultdict(list)
    for c in sorted(panel(), key=lambda v: v["quarter"]):
        history = series[c["issuer"], c["segment"]]
        if len(history) >= 4:
            yield c, history[-4:]
        history.append(c)


def restrict(c, h, s, pad):
    if len(h) != 4 or any(
        (p["issuer"], p["segment"]) != (c["issuer"], c["segment"])
        or p["quarter"] >= c["quarter"]
        for p in h
    ):
        raise ValueError("not a past window")
    x = packet(c, STAGES[s], s == "coarse")
    if pad is not None:
        for k in "PM":
            obs = [Fraction(p["y"][k], p["scale"]) for p in h]
            lo = ceil((min(obs) - pad) * c["scale"])
            hi = floor((max(obs) + pad) * c["scale"])
            x[k] = [max(lo, x[k][0]), min(hi, x[k][1])]
    return x


def stress():
    for c, h in windows():
        actual = leaders(c["y"])
        for s in ["volume_fx", "coarse"]:
            ref = "".join(solve(restrict(c, h, s, None)))
            for pad in (None, 0, 1, 2, 3):
                x = restrict(c, h, s, pad)
                possible = "".join(solve(x))
                assert set(possible) <= set(ref)
                yield dict(
                    id=c["id"],
                    issuer=c["issuer"],
                    segment=c["segment"],
                    quarter=c["quarter"],
                    past=" ".join(p["id"] for p in h),
                    stage=s,
                    pad="base" if pad is None else pad,
                    p_lo=x["P"][0] / c["scale"],
                    p_hi=x["P"][1] / c["scale"],
                    m_lo=x["M"][0] / c["scale"],
                    m_hi=x["M"][1] / c["scale"],
                    actual=actual,
                    possible=possible,
                    size=len(possible),
                    excludes=int(not compatible(x, c["y"])),
                    lost=int(not set(actual) <= set(possible)),
                    empty=int(not possible),
                    single=int(len(possible) == 1),
                    false_unique=int(len(possible) == 1 and possible != actual),
                    wrong_driver=int(len(possible) == 1 and possible not in actual),
                )


if __name__ == "__main__":
    rows = list(stress())
    save("history", rows)
    save(
        "history_summary",
        aggregate(
            rows,
            ["stage", "pad"],
            [
                "size",
                "excludes",
                "lost",
                "empty",
                "single",
                "false_unique",
                "wrong_driver",
            ],
        ),
    )
