"""Score the named mechanism, direction and acquisition budget of hosted proposals."""

import csv
import json
from fractions import Fraction
from statistics import mean

from .design import FIELDS, HERE, REPO
from .natural_design import PACKETS, inputs, packet

NEED = dict(Y="pm", L="ms", N="rps", U="cfs", F="fs")


def read_values(record):
    return {
        k: Fraction(str(record[name])) for k, name in FIELDS.items() if name in record
    }


def measures(row):
    r, p, c, f, m, s = [row[k] for k in "rpcfms"]
    return dict(Y=p / m, L=m / s, N=(r - p) / s, U=(c - f) / s, F=f / s)


def effects(before, after):
    a, b = measures(before), measures(after)
    changes = {k: b[k] - a[k] for k in a}
    impact = dict(
        Y=changes["Y"] * (a["L"] + b["L"]) / 2,
        L=changes["L"] * (a["Y"] + b["Y"]) / 2,
        N=changes["N"],
        U=-changes["U"],
        F=-changes["F"],
    )
    diff = (after["r"] - after["c"]) / after["s"] - (
        before["r"] - before["c"]
    ) / before["s"]
    assert sum(impact.values()) == diff
    return changes, impact


def sign(x):
    return "+" if x > 0 else "-" if x < 0 else "0"


def largest(impact, budget):
    return max(
        (k for k in NEED if len(NEED[k]) <= budget), key=lambda k: abs(impact[k])
    )


def score(indicator, predicted, profit, changes, impact):
    truth = sign(changes[indicator])
    hit = truth == predicted
    cost = len(NEED[indicator])
    frac = abs(impact[indicator]) / sum(map(abs, impact.values()))
    return dict(
        metric=indicator,
        predicted=predicted,
        actual=truth,
        metric_hit=int(hit),
        predicted_profit=profit,
        actual_profit=sign(sum(impact.values())),
        profit_hit=(
            None if profit is None else int(sign(sum(impact.values())) == profit)
        ),
        leader=largest(impact, 3),
        signed_leader=int(hit and indicator == largest(impact, 3)),
        fields=NEED[indicator],
        cost=cost,
        verified=int(cost <= 2),
        share=float(frac),
        score2=float(frac * hit * (cost <= 2)),
        score3=float(frac * hit),
    )


def answers():
    raw = json.loads((HERE / "hypotheses.json").read_text())
    assert set(raw) == set(PACKETS)
    index = {}
    for name, plan in PACKETS.items():
        for (idx, arm), (case, k, direction, profit, text) in zip(
            plan, raw[name], strict=True
        ):
            assert (
                case == idx + 1
                and k in NEED
                and direction in ("+", "-")
                and profit in ("+", "-")
            )
            assert (idx, arm) not in index and text.strip()
            index[idx, arm] = dict(
                name=name, text=text, metric=k, direction=direction, profit=profit
            )
    assert set(index) == {(i, a) for i in range(8) for a in "VC"}
    return index


def run():
    records = inputs()
    actual = json.loads((REPO / "benchmarks/airline_outcomes_2025.json").read_text())
    outcomes = {item["issuer"]: item for item in actual}
    assert len(outcomes) == len(records) == 8
    found = answers()
    detailed, summary, pairs = [], {}, []
    for i, rec in enumerate(records):
        issuer = rec["issuer"]
        out = outcomes[issuer]
        assert rec["cutoff"] < out["source"]["reported"]
        before, after = read_values(rec["q2_prior"]), read_values(out["actual"])
        changes, impact = effects(before, after)
        old, prior_impact = effects(
            read_values(rec["q1_prior"]), read_values(rec["q1"])
        )
        options = {}
        for arm in "VC":
            proposal = found[i, arm]
            options[arm] = proposal["metric"], proposal["direction"], proposal["profit"]
        prev = largest(prior_impact, 2)
        options["Q1"] = prev, sign(old[prev]), sign(sum(prior_impact.values()))
        for k in NEED:
            for direction in ("+", "-"):
                options[k + direction] = k, direction, None
        for budget in (2, 3):
            leader = largest(impact, budget)
            options[f"upper{budget}"] = leader, sign(changes[leader]), None
        both = {}
        for arm, prediction in options.items():
            res = score(*prediction, changes, impact)
            detailed.append(
                dict(
                    case=i + 1,
                    issuer=issuer,
                    arm=arm,
                    **res,
                    **{k + "_effect": float(v) for k, v in impact.items()},
                    source=out["source"]["url"],
                )
            )
            both[arm] = res
        a, b = both["V"], both["C"]
        pairs.append(
            dict(
                issuer=issuer,
                V=a["metric"] + a["predicted"],
                C=b["metric"] + b["predicted"],
                actual=a["leader"] + sign(changes[a["leader"]]),
                profit=a["actual_profit"],
                V2=a["score2"],
                C2=b["score2"],
                diff=b["score2"] - a["score2"],
                V3=a["score3"],
                C3=b["score3"],
            )
        )
    for arm in options:
        selected = [row for row in detailed if row["arm"] == arm]
        summary[arm] = {
            k: mean(r[k] for r in selected) for k in ("cost", "score2", "score3")
        }
        for k in ("verified", "metric_hit", "signed_leader", "profit_hit"):
            if selected[0][k] is not None:
                summary[arm][k] = sum(r[k] for r in selected)
    stats = dict(
        pairs=pairs,
        summary=summary,
        delta=mean(x["diff"] for x in pairs),
        changed=sum(x["V"][0] != x["C"][0] for x in pairs),
        overruns=sum(len(a["text"]) > 85 for a in found.values()),
    )
    return stats, detailed


def save():
    stats, detailed = run()
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / "natural.json").write_text(json.dumps(stats, indent=2) + "\n")
    with (out / "natural.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, list(detailed[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(detailed)
    (out / "packets.json").write_text(
        json.dumps({k: packet(k) for k in PACKETS}, ensure_ascii=False, indent=2) + "\n"
    )
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    save()
