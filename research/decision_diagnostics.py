"""Paired checks of exploratory rules. Keep repeated cues in their calendar quarter."""

import csv
from statistics import mean

import numpy as np

from research.decision_inputs import ROOT
from research.decision_utility import save
from research.prior_probe import CUES


def read(name):
    with (ROOT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def paired(pairs, a, b, draws, quarters):
    delta = [int(r[a]["hit"]) - int(r[b]["hit"]) for r in pairs]
    by = [
        [d for d, r in zip(delta, pairs, strict=True) if r["fixed"]["quarter"] == q]
        for q in quarters
    ]
    den = draws @ [len(g) for g in by]
    keep = den > 0
    lo, hi = np.percentile(
        (draws @ [sum(g) for g in by])[keep] / den[keep], [2.5, 97.5]
    )
    return dict(
        a=a,
        b=b,
        n=len(pairs),
        a_correct=sum(int(r[a]["hit"]) for r in pairs),
        b_correct=sum(int(r[b]["hit"]) for r in pairs),
        wins=delta.count(1),
        losses=delta.count(-1),
        change=mean(delta),
        lo=lo,
        hi=hi,
        draws=int(keep.sum()),
        wins_by_quarter=" ".join(str(g.count(1)) for g in by),
        losses_by_quarter=" ".join(str(g.count(-1)) for g in by),
        quarters=" ".join(quarters),
    )


def run():
    panels = {}
    for r in read("outcomes"):
        panels.setdefault((r["id"], r["cue"]), {})[r["policy"]] = r
    for name in ("fixed", "expanded"):
        for r in read(name):
            panel = panels[r["id"], r["cue"]]
            assert name not in panel
            panel[name] = r
    comparisons, diagnostics = [], []
    for source in ("original", "auto"):
        rows = [r for r in panels.values() if r["fixed"]["source"] == source]
        qs = sorted({r["fixed"]["quarter"] for r in rows})
        draws = np.random.default_rng(20261214).multinomial(
            len(qs), np.full(len(qs), 1 / len(qs)), 10000
        )
        groups = {
            "all": rows,
            **{c: [r for r in rows if r["fixed"]["cue"] == c] for c in CUES},
        }
        tips = [r for r in rows if r["fixed"]["cue"] != "none"]
        groups["correct_tip"] = [
            r for r in tips if r["fixed"]["cue"] in r["fixed"]["actual"]
        ]
        groups["wrong_tip"] = [
            r for r in tips if r["fixed"]["cue"] not in r["fixed"]["actual"]
        ]
        groups["followed_wrong"] = [
            r for r in groups["wrong_tip"] if r["fixed"]["cue"] == r["astra"]["first"]
        ]
        for issuer in sorted({r["astra"]["issuer"] for r in rows}):
            groups[issuer] = [r for r in rows if r["astra"]["issuer"] == issuer]
        for cue, pairs in groups.items():
            if not pairs:
                continue
            for a, b in [
                ("local", "fixed"),
                ("fixed", "astra"),
                ("expanded", "astra"),
                ("local", "astra"),
                ("decision", "astra"),
            ]:
                comparisons.append(
                    dict(source=source, group=cue, **paired(pairs, a, b, draws, qs))
                )
            changed = [r for r in pairs if int(r["expanded"]["changed"])]
            diagnostics.append(
                dict(
                    source=source,
                    group=cue,
                    n=len(pairs),
                    cases=len({r["fixed"]["id"] for r in pairs}),
                    decision_tied=sum(
                        len(r["decision"]["co_optimal"]) > 1 for r in pairs
                    ),
                    native_optimal=sum(
                        r["astra"]["letter"] in r["decision"]["co_optimal"]
                        for r in pairs
                    ),
                    changed=len(changed),
                    changed_cases=len({r["fixed"]["id"] for r in changed}),
                    native_U=mean(float(r["expanded"]["original_U"]) for r in pairs),
                    expanded_U=mean(float(r["expanded"]["expanded_U"]) for r in pairs),
                )
            )
    save(ROOT / "diagnostics.csv", diagnostics)
    save(ROOT / "exploratory_pairs.csv", comparisons)


if __name__ == "__main__":
    run()
