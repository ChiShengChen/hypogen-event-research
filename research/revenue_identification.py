"""Integer partial identification of dominant revenue drivers, with witnesses."""

from itertools import combinations, product
from statistics import mean
from collections import defaultdict
from pathlib import Path
import json
import csv
import hashlib
from research.revenue_panel import (
    KEYS,
    ROOT,
    STAGES,
    TEST,
    SOURCE,
    packet,
    panel,
    batches,
)


def leaders(y):
    peak = max(map(abs, y.values()))
    return "".join(k for k in KEYS if abs(y[k]) == peak)


def compatible(x, y):
    return (
        all(x[k][0] <= y[k] <= x[k][1] for k in KEYS)
        and x["sum"][0] <= sum(y.values()) <= x["sum"][1]
    )


def witness(x, k):
    """Try a proposed leader's values. Sum of integer intervals has no gaps."""
    # Prefer a strict witness when possible, then permit ties.
    vals = sorted(range(x[k][0], x[k][1] + 1), key=abs)
    for gap, t in product((1, 0), vals):
        cap = abs(t) - gap
        box = {j: (max(lo, -cap), min(hi, cap)) for j in KEYS for lo, hi in [x[j]]}
        box[k] = (t, t)
        if any(a > b for a, b in box.values()):
            continue
        y = {j: a for j, (a, b) in box.items()}
        need = max(0, x["sum"][0] - sum(y.values()))
        if sum(y.values()) > x["sum"][1]:
            continue
        for j, (_, b) in box.items():
            step = min(need, b - y[j])
            y[j] += step
            need -= step
        if need == 0:
            assert compatible(x, y) and k in leaders(y)
            return y
    return None


def solve(x):
    return {k: y for k in KEYS if (y := witness(x, k)) is not None}


def enumerate_small(x):
    """Independent exhaustive check for tasks with at most two unknown coordinates."""
    grid = [range(x[k][0], x[k][1] + 1) for k in KEYS]
    if sum(len(g) > 1 for g in grid) > 2:
        raise ValueError("large grid")
    possible = set()
    for v in product(*grid):
        if x["sum"][0] <= sum(v) <= x["sum"][1]:
            possible.update(k for k, t in zip(KEYS, v) if abs(t) == max(map(abs, v)))
    return "".join(k for k in KEYS if k in possible)


def center(x):
    # After V,F are revealed, fill P,M as close as possible to their range centers.
    lo, hi = x["P"]
    fixed = x["V"][0] + x["F"][0]
    rem = sum(x["sum"]) / 2 - fixed
    mid = sum(x["M"]) / 2
    p = min(hi, max(lo, ((lo + hi) / 2 + rem - mid) / 2))
    m = min(x["M"][1], max(x["M"][0], rem - p))
    p = min(hi, max(lo, rem - m))
    return leaders(dict(P=p, M=m, V=x["V"][0], F=x["F"][0]))


def scores(gold, actual, pred):
    return dict(
        exact=int(pred == gold),
        contains_actual=int(set(actual) <= set(pred)),
        wrong_single=int(len(gold) > 1 and len(pred) == 1),
        size=len(pred),
        empty=int(not pred),
        jaccard=len(set(pred) & set(gold)) / len(set(pred) | set(gold)),
    )


def save(name, rows):
    with (ROOT / (name + ".csv")).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def load_answers():
    from research import revenue_panel as rp
    from research.counterfactual import digest
    import re

    plan = json.loads((ROOT / "plan.json").read_text())
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    assert (
        plan["generator"] == sha(Path(rp.__file__))
        and plan["source"] == sha(SOURCE)
        and plan["spec"] == sha(ROOT / "PLAN.md")
    )
    answers = {}
    records = {}
    for key, task, ids in batches():
        assert plan["tasks"][key] == task
        stage = key.rsplit("-", 1)[0]
        for arm, prompt in plan["prompts"].items():
            name = arm + "-" + key
            rec = json.loads((ROOT / "calls" / (name + ".json")).read_text())
            txt = prompt + plan["suffix"] + json.dumps(task, ensure_ascii=False)
            assert (
                rec["prompt_sha256"] == hashlib.sha256(txt.encode()).hexdigest()
                and rec["model"] == plan["model"]
            )
            records[name] = rec["result"]
            assert set(rec["result"]) == set(task)
            for i, idx in enumerate(ids):
                bits = rec["result"][f"T{i}"]
                assert re.fullmatch("[01]{4}", bits)
                answers[idx, stage, arm] = "".join(
                    k for k, b in zip(KEYS, bits) if b == "1"
                )
    seal = json.loads((ROOT / "seal.json").read_text())
    assert seal == dict(plan=sha(ROOT / "plan.json"), answers=digest(records))
    return answers


def structural(cases):
    rows = []
    proof = []
    combos = []
    sensitivity = []
    for c in cases:
        actual = leaders(c["y"])
        prev = KEYS
        tags = {k: c[k] for k in ["id", "issuer", "quarter", "segment"]}
        for stage, known in STAGES.items():
            x = packet(c, known, stage == "coarse")
            assert compatible(x, c["y"])
            ws = solve(x)
            gold = "".join(ws)
            assert set(actual) <= set(gold) <= set(prev)
            if len(known) >= 2:
                assert enumerate_small(x) == gold
            rows.append(
                dict(
                    **tags,
                    stage=stage,
                    scale=c["scale"],
                    actual=actual,
                    gold=gold,
                    size=len(gold),
                    unique=int(len(gold) == 1),
                    resolved=int(gold == actual),
                )
            )
            for k, y in ws.items():
                proof.append(
                    dict(
                        id=c["id"],
                        stage=stage,
                        possible=k,
                        **{j: y[j] / c["scale"] for j in KEYS},
                    )
                )
            prev = gold
        assert prev == actual
        for n in range(5):
            for keys in combinations(KEYS, n):
                known = "".join(keys)
                val = "".join(solve(packet(c, known)))
                combos.append(
                    dict(
                        id=c["id"],
                        known=known or "-",
                        n=n,
                        size=len(val),
                        unique=int(len(val) == 1),
                        resolved=int(val == actual),
                    )
                )
        for bound, exact in [
            (7, False),
            (8, False),
            (10, False),
            (15, False),
            (8, True),
        ]:
            for s in STAGES:
                x = packet(c, STAGES[s], s == "coarse", bound, exact)
                val = "".join(solve(x))
                sensitivity.append(
                    dict(
                        bound=bound,
                        zero_slack=int(exact),
                        stage=s,
                        empty=int(not val),
                        excludes_report=int(not compatible(x, c["y"])),
                        unique=int(len(val) == 1),
                        recover=int(val == actual),
                    )
                )
    save("identified", rows)
    save("witnesses", proof)
    save(
        "disclosures", aggregate(combos, ["n", "known"], ["size", "unique", "resolved"])
    )
    save(
        "sensitivity",
        aggregate(
            sensitivity,
            ["bound", "zero_slack", "stage"],
            ["empty", "excludes_report", "unique", "recover"],
        ),
    )
    save("stages", aggregate(rows, ["stage"], ["size", "unique", "resolved"]))
    return rows


def aggregate(rows, keys, measures):
    groups = defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in keys)].append(r)
    return [
        dict(
            zip(keys, key),
            cases=len(group),
            **{m: sum(r[m] for r in group) for m in measures},
        )
        for key, group in groups.items()
    ]


def compare(cases, rows, answers):
    reports = []
    for r in rows:
        s = r["stage"]
        if s not in TEST:
            continue
        idx = r["id"]
        c = cases[idx]
        x = packet(c, STAGES[s], s == "coarse")
        baseline = {"all": KEYS, "center": center(x), "solver": r["gold"]}
        for arm in ("direct", "check"):
            if answers:
                baseline[arm] = answers[idx, s, arm]
        for method, pred in baseline.items():
            reports.append(
                dict(
                    id=idx,
                    issuer=c["issuer"],
                    quarter=c["quarter"],
                    stage=s,
                    method=method,
                    actual=r["actual"],
                    gold=r["gold"],
                    pred=pred,
                    **scores(r["gold"], r["actual"], pred),
                )
            )
    save("predictions", reports)
    result = []
    for group in [
        "all",
        *TEST,
        "PG",
        "KMB",
        *sorted({c["quarter"] for c in cases.values()}),
    ]:
        for method in dict.fromkeys(r["method"] for r in reports):
            subset = [
                r
                for r in reports
                if r["method"] == method
                and group in ("all", r["issuer"], r["quarter"], r["stage"])
            ]
            unique = [r for r in subset if len(r["gold"]) == 1]
            result.append(
                dict(
                    group=group,
                    method=method,
                    n=len(subset),
                    exact=sum(r["exact"] for r in subset),
                    unique=len(unique),
                    correct_unique=sum(r["exact"] for r in unique),
                    ambiguous=len(subset) - len(unique),
                    false_single=sum(r["wrong_single"] for r in subset),
                    actual_covered=sum(r["contains_actual"] for r in subset),
                    empty=sum(r["empty"] for r in subset),
                    mean_size=mean(r["size"] for r in subset),
                    jaccard=mean(r["jaccard"] for r in subset),
                )
            )
    save("summary", result)
    checks = []
    for method in dict.fromkeys(r["method"] for r in reports):
        q = {
            (r["id"], r["stage"]): set(r["pred"])
            for r in reports
            if r["method"] == method
        }
        bad = [i for i in cases if not q[i, "coarse"] <= q[i, "volume_fx"]]
        checks.append(
            dict(method=method, n=len(cases), violations=len(bad), ids=" ".join(bad))
        )
    save("monotonicity", checks)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--structural-only", action="store_true")
    args = p.parse_args()
    cases = {c["id"]: c for c in panel()}
    rows = structural(cases.values())
    if not args.structural_only:
        compare(cases, rows, load_answers())
