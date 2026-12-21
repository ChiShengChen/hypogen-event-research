"""Post-hoc sensitivity of a stock-flow posterior to failures of provenance and trust."""

from collections import defaultdict
from statistics import fmean

from research_app.channel_inference import account, posterior
from research_app.mechanism_distribution import discrete_quantile

from .extension import make


def predict(b):
    scenarios = [(account(b, h, s), p) for h, s, p in posterior(b)]
    return [
        100 * sum(p for r, p in scenarios if r["q2"] > b["net"]),
        *[
            discrete_quantile([(r[k], p) for r, p in scenarios], 0.5)
            for k in ("q2", "delta")
        ],
    ]


def corrupt(b, alias, swap):
    by_name = {row[0]: row[-1] for row in b["reports"]}
    mapping = {"A": "B", "B": "A", "C": "D", "D": "C"}
    reports = []
    seen = set()
    for name, field, value, rate in b["reports"]:
        acc = by_name[mapping[name]] if swap else rate
        reports.append(["copy" if alias and name in seen else name, field, value, acc])
        seen.add(name)
    return {**b, "reports": reports}


def run(seeds=range(20000, 20100)):
    rows = defaultdict(list)
    for seed in seeds:
        public, hidden = make(seed)
        for k, b in public.items():
            gold = hidden[k]
            truth = int(gold["q2"] > b["net"])
            for mode, v in [
                ("intact", b),
                ("alias", corrupt(b, True, False)),
                ("swapped", corrupt(b, False, True)),
                ("both", corrupt(b, True, True)),
                ("ledger", {**b, "reports": []}),
            ]:
                p, y, d = predict(v)
                rows[mode].append(
                    [
                        (p / 100 - truth) ** 2,
                        abs(y - gold["q2"]),
                        abs(d - gold["delta"]),
                        float((p > 50) == truth),
                    ]
                )
    return {
        mode: {
            "n": len(vals),
            **{
                k: round(fmean(v[i] for v in vals), 7)
                for i, k in enumerate(("brier", "mae", "cf_mae", "hit"))
            },
        }
        for mode, vals in rows.items()
    }
