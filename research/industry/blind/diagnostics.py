"""Secondary checks on display coverage. No regrading, imputation, or silent retries."""

from statistics import mean
from .design import ARMS, HERE, RAW, CASES, read, write
from .panels import RATERS, assignment, run


def diagnostics():
    records = run()
    common = [
        k
        for k, r in records.items()
        if all(len(r[a]["selected"]) + sum("lead" in p for p in r[a].get("pending", ())) == 2 for a in ARMS)
    ]
    votes = {i: read(RAW / f"judge{i}.json") for i in RATERS}
    partial = {}
    for k, row in records.items():
        partial[k] = {}
        for a, r in row.items():
            n = len(r["selected"])
            full = []
            selected = []
            for i in RATERS:
                c = next(label for label, arm in assignment(i)[k].items() if arm == a)
                q1, q2, d, *_ = votes[i][k][c]
                full.append((sum(q1) + sum(q2)) / 2 + d)
                selected.append(sum(sum(slot) for slot in (q1, q2)[:n]) / 2 + (d if n == 2 else 0))
            partial[k][a] = dict(desk=mean(full), selected_slot_rescore=mean(selected))
    return dict(
        both_slots_all_three=common,
        common_desk={a: mean(partial[k][a]["desk"] for k in common) for a in ARMS},
        selected_slot_rescore={a: mean(partial[k][a]["selected_slot_rescore"] for k in CASES) for a in ARMS},
        per_event=partial,
        rejection_log=[
            dict(case=k, arm=a, **q)
            for k, r in records.items()
            for a, auto in r.items()
            for q in auto["rejected"]
        ],
    )


if __name__ == "__main__":
    write(HERE / "diagnostics.json", diagnostics())
