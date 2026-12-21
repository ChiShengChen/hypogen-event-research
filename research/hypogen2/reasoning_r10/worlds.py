"""Synthetic operating pilots. The label builder has no estimator imports."""

from itertools import product
from random import Random
from statistics import fmean

AXES = "ABCDZ"
KINDS = ("constant", "pair", "context", "higher")
PROFILES = ("stable", "fragile", "drift", "independent")


def draw_law(rng, kind):
    lead, second, third, proxy = rng.sample("ABCD", 4)

    def signed(size):
        return size * rng.choice([-1, 1])

    effects = {
        lead: signed(rng.randint(5, 7)),
        second: signed(rng.randint(2, 4)),
        third: signed(rng.randint(0, 2)),
    }
    if kind == "pair":
        effects["".join(sorted(lead + second))] = signed(rng.randint(4, 7))
    if kind == "context":
        effects[third + "Z"] = signed(rng.randint(5, 9))
    if kind == "higher":
        effects["".join(sorted(second + third + "Z"))] = signed(rng.randint(6, 9))
        effects["".join(sorted(lead + proxy))] = signed(3)
    return effects, proxy


def value(law, row):
    total = 0
    for group, scale in law.items():
        for name in group:
            if row[AXES.index(name)] == "0":
                scale = -scale
        total += scale
    return total


def ground(law):
    outcomes = {"".join(x): value(law, "".join(x)) for x in product("01", repeat=5)}
    ace = {
        a: fmean(
            outcomes[k[:i] + "1" + k[i + 1 :]] - v
            for k, v in outcomes.items()
            if k[i] == "0"
        )
        for i, a in enumerate("ABCD")
    }
    ordered = sorted(ace, key=lambda a: -abs(ace[a]))
    assert abs(ace[ordered[0]]) > abs(ace[ordered[1]])
    return ordered[0], ace


def bits(rng, n):
    return "".join(rng.choices("01", k=n))


def pilot(rng, kind):
    law, proxy = draw_law(rng, kind)
    leader, ace = ground(law)
    intercept = rng.randint(50, 75)
    z_shift = rng.choice([-6, -3, 3, 6])
    raw = []
    for _ in range(12):
        u = rng.choice(["0", "1"])
        row = list(bits(rng, 5))
        row[AXES.index(proxy)] = u if rng.random() < 0.9 else str(1 - int(u))
        row[AXES.index(leader)] = u if rng.random() < 0.6 else str(1 - int(u))
        row = "".join(row)
        y = (
            intercept
            + value(law, row)
            + (2 * int(u) - 1) * 10
            + z_shift * int(row[-1])
            + rng.randint(-1, 1)
        )
        raw.append([row, y])
    while True:
        start, end = bits(rng, 4), bits(rng, 4)
        change = [value(law, end + z) - value(law, start + z) for z in "01"]
        if (
            start != end
            and min(map(abs, change)) >= 2
            and (kind not in ("context", "higher") or change[0] * change[1] < 0)
        ):
            break
    pairs = []
    for i in range(14):
        z = str(i % 2)
        while True:
            left, right = bits(rng, 4), bits(rng, 4)
            if left != right and {left, right} != {start, end}:
                break
        observed = (
            value(law, right + z) - value(law, left + z) + rng.choice([-1, 0, 0, 0, 1])
        )
        pairs.append([left + z, right + z, observed])
    rng.shuffle(pairs)
    interaction = max(
        [x for x in law if len(x) > 1], key=lambda a: abs(law[a]), default="-"
    )
    return (
        {"history": raw, "deploy": [start, end]},
        pairs,
        {
            "regime": kind,
            "leader": leader,
            "ace": ace,
            "effects": law,
            "proxy": proxy,
            "link": interaction,
            "delta": change,
        },
    )


def news(rng, profile):
    names = rng.sample("abcde", 5)
    truth = bits(rng, 19)
    reports = {}

    def witness(p, now):
        return "".join(
            t if rng.random() < (p if i < 18 else now) else str(1 - int(t))
            for i, t in enumerate(truth)
        )

    rates = [0.65, 0.9, 0.75, 0.57, 0.8]
    if profile == "fragile":
        rates = [0.48, 0.87, 0.71, 0.57, 0.78]
    for i, k in enumerate(names):
        reports[k] = witness(rates[i], 1 - rates[i] if profile == "drift" else rates[i])
    copy = []
    if profile != "independent":
        reports[names[-1]] = "".join(
            t if rng.random() < 0.93 else str(1 - int(t)) for t in reports[names[0]]
        )
        copy = sorted([names[0], names[-1]])
    return {"closed": truth[:-1], "reports": reports}, {
        "clone": "".join(copy) or "-",
        "context": int(truth[-1]),
        "profile": profile,
    }


def make(seed):
    rng = Random(seed)
    obs = {}
    experiments = {}
    keys = {}
    for batch in range(2):
        # Balanced within each arm and batch. Independently randomized market profiles.
        kinds = list(KINDS) * 5
        profiles = list(PROFILES) * 5
        rng.shuffle(kinds)
        rng.shuffle(profiles)
        for i, (kind, profile) in enumerate(zip(kinds, profiles, strict=True)):
            k = f"U{1 + i + batch * 20:02}"
            b, p, h = pilot(rng, kind)
            n, secret = news(rng, profile)
            obs[k] = {**b, **n}
            experiments[k] = p
            keys[k] = {**h, **secret, "gain": h["delta"][secret["context"]]}
    return obs, experiments, keys
