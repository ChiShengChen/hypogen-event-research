"""Keep evidence coverage, proof-supported conclusions and point loss separate."""

from collections import Counter
from statistics import fmean

from research.hypogen2.reasoning_r2.score import effect
from research_app.experiment_partner import consult, negotiate
from research_app.verified_contrasts import inspect_claim

from .packets import ARMS
from .policies import outcome


def mean(values):
    xs = [x for x in values if x is not None]
    return round(fmean(xs), 8) if xs else None


def metrics(proof, answer, truth):
    if not answer:
        return {
            "supported": 0,
            "status": 0,
            "overclaim": None,
            "outside": None,
            "mae": None,
            "point_direction": None,
        }
    labels = answer[:3]
    p = answer[3:5]
    audit = inspect_claim(proof, labels, p)
    expected = proof["status"]
    return {
        "supported": sum(
            s in ("P", "N") and s == t for s, t in zip(labels, expected, strict=True)
        )
        / 3,
        "status": 1 - len(audit["conflicts"]) / 3,
        "overclaim": sum(
            s in ("P", "N") and s != t for s, t in zip(labels, expected, strict=True)
        )
        / 3,
        "outside": len(audit["outside"]) / 2,
        "mae": fmean(abs(v - y) for v, y in zip(p, truth[:2], strict=True)),
        "point_direction": fmean(
            int((v > 0) == (y > 0)) for v, y in zip(p, truth[:2], strict=True)
        ),
    }


def assess(case, h, row, reviews):
    proposal, _second, draft, final = row["answers"]
    readings = row["readings"]
    actual = [j for j, _ in readings]
    proof = consult(case, readings)["proof"]
    selected = outcome(case, h, actual)
    labels = proof["status"]
    if selected["identified"] != sum(l in ("P", "N") for l in labels) / 3:
        raise ValueError("inconsistent determinations")
    if any(
        s in ("N", "P") and (s == "P") != (v > cut)
        for s, v, cut in zip(labels, h["effects"], case["cuts"], strict=True)
    ):
        raise ValueError("false certificate")
    first = proposal[:2] if proposal else []
    repaired = negotiate(case, [], first)["plan"] if first else []
    return {
        **row,
        "valid": all(row["answers"]),
        "proof": proof,
        "reviews": reviews,
        "proposal": outcome(case, h, first),
        "repaired_pair": outcome(case, h, repaired),
        "executed": selected,
        "review": inspect_claim(proof, draft[:3], draft[3:5]) if draft else None,
        "draft": metrics(proof, draft, h["effects"]),
        "final": {
            **metrics(proof, final, h["effects"]),
            "research": fmean(map(sum, reviews)),
        },
    }


def summarize(rows):
    metrics = list(rows[0]["direct"]["final"])

    def single(arm):
        items = [row[arm] for row in rows]

        def means(group):
            return {k: mean(x[group][k] for x in items) for k in items[0][group]}

        return {
            "valid": sum(x["valid"] for x in items),
            **{
                g: means(g)
                for g in ("proposal", "repaired_pair", "executed", "draft", "final")
            },
            "checks": [
                dict(
                    Counter(
                        (x["decisions"][i] or {}).get("reason", "invalid")
                        for x in items
                    )
                )
                for i in range(2)
            ],
            "changed_first": sum(
                bool(
                    x["answers"][0]
                    and x["readings"]
                    and x["answers"][0][0] != x["readings"][0][0]
                )
                for x in items
            ),
            "changed_second": sum(
                bool(
                    x["answers"][1]
                    and len(x["readings"]) == 2
                    and x["answers"][1][0] != x["readings"][1][0]
                )
                for x in items
            ),
            "changed_status": sum(
                bool(
                    x["answers"][2]
                    and x["answers"][3]
                    and x["answers"][2][:3] != x["answers"][3][:3]
                )
                for x in items
            ),
            "criteria": [
                mean(j[i] for x in items for j in x["reviews"]) for i in range(6)
            ],
            "judges": [mean(sum(x["reviews"][i]) for x in items) for i in (0, 1)],
        }

    def delta(group, k):
        sign = -1 if k in ("mae", "overclaim", "outside") else 1
        pairs = [(x["assisted"][group][k], x["direct"][group][k]) for x in rows]
        return effect(
            [
                round(sign * (a - b), 12)
                for a, b in pairs
                if a is not None and b is not None
            ]
        )

    return {
        "n": len(rows),
        "paired_valid": sum(all(x[a]["valid"] for a in ARMS) for x in rows),
        "same_pair": sum(
            sorted(t for t, _ in x["direct"]["readings"])
            == sorted(t for t, _ in x["assisted"]["readings"])
            for x in rows
        ),
        **{a: single(a) for a in ARMS},
        "advantage": {k: delta("final", k) for k in metrics},
        "draft_advantage": delta("draft", "supported"),
        "coverage_advantage": delta("executed", "identified"),
    }
