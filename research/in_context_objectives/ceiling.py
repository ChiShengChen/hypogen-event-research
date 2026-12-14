"""Post-outcome diagnostic. Decompose the visible gain into attainable and excess gains."""

import sys
from design import bank, ARMS, errors
from analysis import RESULTS, full_solution, savecsv
from diagnostics import exact_loss
from runner import replay


def decompose(model):
    answers, _ = replay(model)
    rows = []
    for b, pack in enumerate(bank()):
        for key, row in pack.items():
            floor, _ = full_solution(row["task"])
            for a in ARMS:
                hs = [answers[b, a, r][key] for r in range(3)]
                observed = [errors(row, h) for h in hs]
                full = [exact_loss(row["task"], h) for h in hs]
                stop = min(range(3), key=observed.__getitem__)
                upper = full[0] - floor
                visible = observed[0] - observed[stop]
                final_gap = full[stop] - floor
                test = errors(row, hs[0], "T") - errors(row, hs[stop], "T")
                assert test == upper - visible - final_gap
                assert upper >= 0 and final_gap >= 0 and visible >= 0
                rows.append(
                    dict(
                        packet=b,
                        key=key,
                        arm=a,
                        initial_headroom=upper,
                        visible_gain=visible,
                        final_excess=final_gap,
                        heldout_gain=test,
                        negative_certificate=int(visible > upper),
                    )
                )
    dest = RESULTS / model
    savecsv(dest / "headroom_tasks.csv", rows)
    by_arm = []
    for a in ARMS:
        part = [r for r in rows if r["arm"] == a]
        stats = dict(
            arm=a,
            optimal_first=sum(x["initial_headroom"] == 0 for x in part),
            improved_S=sum(x["visible_gain"] > 0 for x in part),
            harmed_T=sum(x["heldout_gain"] < 0 for x in part),
        )
        stats.update(
            {
                k: sum(x[k] for x in part)
                for k in [
                    "initial_headroom",
                    "visible_gain",
                    "final_excess",
                    "heldout_gain",
                    "negative_certificate",
                ]
            }
        )
        by_arm.append(stats)
    savecsv(dest / "headroom.csv", by_arm)
    print(model, by_arm[6])


if __name__ == "__main__":
    for m in sys.argv[1:]:
        decompose(m)
