"""Score the exploratory follow-up independently of the main comparisons."""

from collections import Counter
import numpy as np
from research.evidence_followup import build
from research.evidence_experiment import ROOT, sources, ARMS
from research.evidence_queries import View, Test, support
from research.evidence_score import responses, assess, cases, FIRMS
from research.decision_utility import save


def routed(rows):
    plans, design, reqs = build()
    book, usage = responses(reqs, "route_responses.jsonl")
    data = {(r["id"], r["method"]): r for r in rows}
    truth = {r["id"]: r["x"] for r in sources()}
    new = []
    for g, items in design.items():
        for key, z in items.items():
            i = z["id"]
            past = data[i, plans[i]]
            v = View(**z["view"])
            test = Test(**z["tests"]["routed"])
            ans = book[g + "-routed"][key]
            detail = assess(support(v), v, test, truth[i], ans)
            for k in (
                "certain",
                "possible",
                "actual",
                "program",
                "threshold",
                "yes",
                "test_factor",
                "absolute",
            ):
                assert past[k] == detail[k]
            new.append(
                dict(
                    issuer=past["issuer"],
                    year=past["year"],
                    id=i,
                    method="routed",
                    known=v.known,
                    value=v.value,
                    center=v.center,
                    scale=v.scale,
                    arm=plans[i],
                    previous_top=past["top"],
                    previous_hit=past["hit"],
                    **detail
                )
            )
    return new, usage


def breakdown(data):
    for a in (*ARMS, "routed"):
        sub = [r for r in data if r["method"] == a]
        for label, rows in [
            ("all", sub),
            *[(f, [r for r in sub if r["issuer"] == f]) for f in FIRMS],
            ("known_wins", [r for r in sub if r["known"] in r["actual"]]),
            ("known_loses", [r for r in sub if r["known"] not in r["actual"]]),
            ("known_unique", [r for r in sub if r["actual"] == r["known"]]),
            (
                "known_loses_unique",
                [r for r in sub if r["known"] not in r["actual"] and not r["tie"]],
            ),
        ]:
            z = {
                k: sum(r[k] for r in rows)
                for k in [
                    "hit",
                    "program_hit",
                    "cover",
                    "robust",
                    "claim",
                    "unsupported",
                ]
            }
            choices = Counter(r["top"] for r in rows)
            yield dict(
                group=label,
                method=a,
                n=len(rows),
                **z,
                picked_known=sum(r["top"] == r["known"] for r in rows),
                price=choices["P"],
                volume=choices["V"],
                currency=choices["F"],
                previous_hit=(
                    sum(r["previous_hit"] for r in rows) if a == "routed" else ""
                ),
                changed=(
                    sum(r["top"] != r["previous_top"] for r in rows)
                    if a == "routed"
                    else ""
                ),
                macro=(
                    round(
                        float(
                            np.mean(
                                [
                                    np.mean([r["hit"] for r in sub if r["issuer"] == f])
                                    for f in FIRMS
                                ]
                            )
                        ),
                        8,
                    )
                    if label == "all"
                    else ""
                )
            )


def main():
    base, _ = cases()
    data, usage = routed(base)
    save(ROOT / "route_usage.csv", usage)
    save(ROOT / "route_decisions.csv", data)
    save(ROOT / "breakdown.csv", list(breakdown(base + data)))


if __name__ == "__main__":
    main()
