"""Post-hoc event influence and the effect of the missing V18 slot on the second panel."""

from statistics import mean
import json

from .design import ARMS, CASES, HERE, write


def sensitivity(results):
    events = results["events"]
    margins = {k: events[k]["v19"]["total"] - events[k]["v18"]["total"] for k in CASES}
    total = sum(margins.values())
    loo = {}
    for key in CASES:
        other = [events[k] for k in CASES if k != key]
        scores = {arm: mean(r[arm]["total"] for r in other) for arm in ARMS}
        loo[key] = dict(**scores, difference=scores["v19"] - scores["v18"])
    # A missing slot can earn 6/2 points plus at most two independence points.
    # This bounds an arithmetic re-score with all other scores held fixed.
    assert [k for k in CASES if events[k]["v18"]["selected"] < 2] == ["D10"]
    return dict(
        margins=margins,
        difference=mean(margins.values()),
        leave_one_out=loo,
        deere_fraction=margins["D10"] / total if total else None,
        fixed_votes_max_deere_credit=5 / len(CASES),
        difference_with_max_credit=(total - 5) / len(CASES),
    )


if __name__ == "__main__":
    write(
        HERE / "sensitivity.json",
        sensitivity(json.loads((HERE / "desk.json").read_text(encoding="utf-8"))),
    )
