"""Binary answers induce at most two actions. Compare the two selected magnitudes."""

from math import fsum
from statistics import mean
from research.issuer_transfer import ROOT, normalize, raw
from research.decision_inputs import automotive
from research.revenue_panel import panel, packet
from research.decision_utility import mass, proposals, worlds, best, save
from research.revenue_identification import leaders
from research.prior_probe import ABC, QUESTIONS


def coverage(labels, weights, pair):
    return fsum(
        w for h, w in zip(labels, weights, strict=True) if any(k in h for k in pair)
    )


def plan(x, scale):
    states = worlds(x)
    k = max("VF", key=lambda key: abs(x[key][0]))
    weights = mass(states, scale, 2)
    labels = [s["label"] for s in states]
    scores = {
        a: coverage(labels, weights, a.replace("K", k)) for a in ("PK", "MK", "PM")
    }
    opts = best(scores)
    table = proposals(dict(bridge=x, menu=dict(zip(ABC, QUESTIONS))), scale)
    six = max(q["local"] for q in table.values())
    upper = max(scores.values())
    base = table["A"]["local_no_query"]
    assert base - 1e-12 <= six <= upper + 1e-12
    return dict(
        K=k,
        base=base,
        six=six,
        upper=upper,
        slack=max(0, upper - six),
        pair=opts[0],
        optimal=" ".join(opts),
        **scores
    )


def compare(y, pair, k):
    left, right = pair.replace("K", k)
    # A comparator oracle supplies this single bit, not the winning magnitude.
    return left if abs(y[left]) >= abs(y[right]) else right


def rows():
    old = list(panel())
    auto = list(automotive())
    new, _ = normalize(raw())
    for cohort, items, bound in (
        ("previous_consumer", old, 8),
        ("previous_auto", auto, 20),
        ("transfer", [dict(id=i, **r) for i, r in new.items()], 20),
    ):
        for r in items:
            p = plan(packet(r, "VF", bound=bound), r["scale"])
            y = r["y"]
            truth = leaders(y)
            row = dict(cohort=cohort, id=r["id"], issuer=r["issuer"], actual=truth, **p)
            for name, pair, ignore in [
                ("price", "PK", "M"),
                ("mix", "MK", "P"),
                ("hidden", "PM", "K"),
                ("chosen", p["pair"], ""),
            ]:
                action = compare(y, pair, p["K"])
                row[name + "_top"] = action
                row[name + "_hit"] = int(action in truth)
                if ignore in ("M", "P"):
                    assert row[name + "_hit"] == int(truth != ignore)
            actions = [compare(y, pair, p["K"]) for pair in p["optimal"].split()]
            row["tie_mean"] = mean(int(a in truth) for a in actions)
            row["tie_min"] = min(int(a in truth) for a in actions)
            row["tie_max"] = max(int(a in truth) for a in actions)
            yield row


def run():
    records = list(rows())
    save(ROOT / "pair_cases.csv", records)
    summaries = []
    for group in dict.fromkeys(
        [r["cohort"] for r in records]
        + [r["issuer"] for r in records if r["cohort"] == "transfer"]
    ):
        data = [r for r in records if r["cohort"] == group or r["issuer"] == group]
        summaries.append(
            dict(
                group=group,
                n=len(data),
                **{
                    k: mean(r[k] for r in data)
                    for k in ("base", "six", "upper", "slack")
                },
                mean_hits=sum(r["tie_mean"] for r in data),
                min_hits=sum(r["tie_min"] for r in data),
                max_hits=sum(r["tie_max"] for r in data),
                strict=sum(r["slack"] > 1e-12 for r in data),
                chosen_PM=sum(r["pair"] == "PM" for r in data),
                **{
                    k: sum(r[k + "_hit"] for r in data)
                    for k in ("price", "mix", "hidden", "chosen")
                }
            )
        )
    save(ROOT / "pair_summary.csv", summaries)


if __name__ == "__main__":
    run()
