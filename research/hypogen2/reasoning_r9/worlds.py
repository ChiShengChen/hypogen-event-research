"""Create paired interventions. Never pass private rows to the inference module."""

from itertools import combinations
from random import Random

from research_app.mechanism_distribution import AXES

REGIMES = ("audit", "noisy", "partial", "blackout")
BAGS = ((0, 1, 3, 6), (1, 2, 3, 4), (0, 2, 3, 5), (0, 1, 4, 5))


def make(seed):
    rng = Random(seed)
    pairs = []
    for regime in REGIMES:
        for ab in combinations(AXES, 2):
            a, b = rng.sample(ab, 2)
            c, d = rng.sample([x for x in AXES if x not in ab], 2)
            bag = list(rng.choice(BAGS))
            label = lambda x: "".join(sorted(x))
            state = {a: bag[3], b: bag[2], c: bag[1], d: bag[0]}
            if regime == "partial":
                ledger = label(a + b)
            else:
                ledger = c
            report = (
                rng.choice([d, label(a + b), label(c + d)])
                if regime != "partial"
                else label(c + d)
            )
            # A sale through a channel, a survey of plans, and an echo of one source.
            true = sum(state[k] for k in report)
            gross = rng.choice([True, False])
            ret = rng.randint(1, 3) if gross else 0
            false = rng.choice([x for x in range(11) if x not in (true, true + ret)])
            good = [report, "gross" if gross else "net", true + ret, ret]
            bad = [report, rng.choice(["prior", "plan", "peer", "segment"]), false, 0]
            if rng.random() < 0.5:
                good, bad = bad, good
            rows = [["U", *good], ["V", *bad]]
            rows.append(rng.choice(rows).copy())
            test_masks = [label(x) for j in (1, 2, 3) for x in combinations(AXES, j)]
            distinguishes = [x for x in test_masks if (a in x) != (b in x)]
            other = [x for x in test_masks if x not in distinguishes]
            n = {"audit": 1, "noisy": 2, "partial": 2, "blackout": 0}[regime]
            informative = rng.sample(distinguishes, n)
            tests = [
                [x, 1.0 if regime == "audit" else rng.choice([0.6, 0.75, 0.85])]
                for x in informative
            ]
            tests += [[x, rng.choice([0.75, 1.0])] for x in rng.sample(other, 3 - n)]
            rng.shuffle(tests)
            info = {
                "bag": bag,
                "base": rng.randint(-7, 6),
                "step": rng.choice([1, 2, 3, 4]),
                "carry": [
                    rng.choice([0.75, 1.0, 1.25]),
                    rng.choice([0.0, 0.25, 0.5]),
                    rng.choice([-0.5, -0.75, -1.0]),
                    rng.choice([0.5, 1.0, 1.5]),
                ],
                "ledger": [ledger, sum(state[k] for k in ledger)],
                "reports": [
                    {"origin": o, "mask": m, "scope": s, "reading": v, "returns": r}
                    for o, m, s, v, r in rows
                ],
                "tests": tests,
            }
            errors = [
                rng.choices([0, -1, 1], [p, (1 - p) / 2, (1 - p) / 2])[0]
                for _, p in tests
            ]
            shock = rng.choice([-2, 0, 2])
            twins = []
            for _ in range(2):
                mix = [state[k] for k in AXES]
                replies = [
                    sum(state[k] for k in m) + err
                    for (m, _), err in zip(tests, errors, strict=True)
                ]
                # Separate outcome implementation in the world generator, including fixed shock.
                components = [
                    state[k] * info["step"] * coef
                    for k, coef in zip(AXES, info["carry"], strict=True)
                ]
                actual = info["base"] + sum(components) + shock
                twins.append(
                    {
                        "weights": mix,
                        "leader": AXES[mix.index(max(mix))],
                        "replies": replies,
                        "actual": actual,
                        "shock": shock,
                        "removed": actual - components[2],
                        "delta": -components[2],
                    }
                )
                state[a], state[b] = state[b], state[a]
            pairs.append((regime, info, twins))
    rng.shuffle(pairs)
    public = {}
    hidden = {}
    for batch in (0, 1):
        order = list(range(24))
        rng.shuffle(order)
        for j, i in enumerate(order):
            regime, info, twins = pairs[i]
            code = f"S{1 + 24 * batch + j:02d}"
            public[code] = info
            hidden[code] = dict(block=i, regime=regime, **twins[batch])
    return public, hidden
