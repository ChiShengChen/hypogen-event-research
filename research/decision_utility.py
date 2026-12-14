"""Plan a disclosure from anonymous inputs. Neither outcomes nor model updates enter here."""

import csv
from collections import Counter
from math import log2, exp, fsum
from pathlib import Path

from research.decision_inputs import ROOT, inputs, fingerprint
from research.prior_probe import KEYS, digest, bit, write_once
from research.revenue_queries import worlds

METHODS = ("astra", "falsify", "information", "decision", "local")
TOL = 1e-12


def save(path, records):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=records[0], lineterminator="\n")
        w.writeheader()
        w.writerows(records)


def entropy(ws):
    if not ws:
        return 0.0
    return -fsum(
        (n / len(ws)) * log2(n / len(ws))
        for n in Counter(w["label"] for w in ws).values()
    )


def best(d):
    peak = max(d.values())
    return [k for k, v in d.items() if peak - v <= TOL]


def mass(ws, scale, sigma):
    """Posterior strictly conditional on the observed grid, before any one-bit query."""
    if sigma is None:
        return [1 / len(ws)] * len(ws)
    logs = [-(w["P"] ** 2 + w["M"] ** 2) / (2 * (scale * sigma) ** 2) for w in ws]
    peak = max(logs)
    a = [exp(v - peak) for v in logs]
    norm = fsum(a)
    return [v / norm for v in a]


def action(ws, weights):
    if not ws:
        return 0.0, ""
    scores = {
        k: fsum(v for w, v in zip(ws, weights, strict=True) if k in w["label"])
        for k in KEYS
    }
    # Ignore impossible actions even for branches with tiny prior mass.
    den = fsum(weights)
    return max(scores.values()), "".join(
        best({k: v / den for k, v in scores.items() if v > 0})
    )


def counterexamples(ws, bridge):
    """One admissible realization for each possible leader, preferring strict wins."""
    result = {}
    for k in KEYS:
        candidates = [w for w in ws if k in w["label"]]
        if candidates:
            w = min(
                candidates,
                key=lambda w: (len(w["label"]), w["P"] ** 2 + w["M"] ** 2, w["P"]),
            )
            result[k] = (w["P"], bridge["V"][0], w["M"], bridge["F"][0])
    return result


def proposals(task, scale, sigma=2):
    x = task["bridge"]
    ws = worlds(x)
    b = max(abs(x[k][0]) for k in "VF")
    unif = mass(ws, scale, None)
    local = mass(ws, scale, sigma)
    base = action(ws, unif)[0]
    soft = action(ws, local)[0]
    table = {}
    for letter, q in task["menu"].items():
        values = [bit(q, w["P"], w["M"], b) for w in ws]
        record = dict(
            question=q,
            n=len(ws),
            no_query=base,
            local_no_query=soft,
            information=entropy(ws),
            decision=0.0,
            local=0.0,
        )
        for ans, name in [(False, "no"), (True, "yes")]:
            ids = [i for i, val in enumerate(values) if val == ans]
            s = [ws[i] for i in ids]
            value, acts = action(s, [unif[i] for i in ids])
            alt, loc = action(s, [local[i] for i in ids])
            record["information"] -= len(s) / len(ws) * entropy(s)
            record["decision"] += value
            record["local"] += alt
            record[name] = dict(
                n=len(s),
                actions=acts,
                local_actions=loc,
                examples=counterexamples(s, x),
            )
        assert record["decision"] + TOL >= base and record["local"] + TOL >= soft
        table[letter] = record
    return table


def select(table, first, native):
    scores = {}
    for letter, option in table.items():
        kill = sum(
            option[a]["n"] for a in ("no", "yes") if first not in option[a]["examples"]
        )
        scores[letter] = {
            "falsify": kill / option["n"],
            **{k: option[k] for k in METHODS[2:]},
        }
    choices = {"astra": native}
    ties = {"astra": ""}
    for m in METHODS[1:]:
        ties[m] = "".join(best({letter: s[m] for letter, s in scores.items()}))
        choices[m] = ties[m][0]
    return choices, ties, scores


def design(items):
    tables = {}
    picks = []
    branches = []
    for (idx, c), item in items.items():
        x = item["task"]["bridge"]
        scale = 10 if item["source"] == "auto" or x["P"][1] == 80 else 1
        if idx not in tables:
            tables[idx] = proposals(item["task"], scale)
            for l, o in tables[idx].items():
                for a in ("no", "yes"):
                    v = o[a]
                    branches.append(
                        dict(
                            id=idx,
                            letter=l,
                            question=o["question"],
                            answer=a,
                            units_per_pp=scale,
                            n=v["n"],
                            total=o["n"],
                            best=v["actions"],
                            local_best=v["local_actions"],
                            possible="".join(v["examples"]),
                            **{
                                k: (
                                    " ".join(map(str, v["examples"][k]))
                                    if k in v["examples"]
                                    else ""
                                )
                                for k in KEYS
                            }
                        )
                    )
        choices, ties, points = select(
            tables[idx], item["first"]["top"], item["native"]
        )
        for m, l in choices.items():
            o = tables[idx][l]
            picks.append(
                dict(
                    id=idx,
                    cue=c,
                    source=item["source"],
                    first=item["first"]["top"],
                    policy=m,
                    letter=l,
                    co_optimal=ties[m],
                    question=o["question"],
                    no_query=o["no_query"],
                    local_no_query=o["local_no_query"],
                    **points[l]
                )
            )
    return picks, branches, tables


def freeze():
    items = inputs()
    picks, branches, tables = design(items)
    lock = dict(
        code=fingerprint(Path(__file__)),
        input_hash=digest(list(items.values())),
        picks=digest(picks),
        branches=digest(branches),
    )
    write_once(ROOT / "selection.json", lock)
    save(ROOT / "selection.csv", picks)
    save(ROOT / "branches.csv", branches)
    return items, picks, tables


if __name__ == "__main__":
    freeze()
