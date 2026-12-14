"""Generate threshold queries in O(n log n) by class-count sweeps."""

import json
from collections import Counter, defaultdict
from pathlib import Path
from research.decision_inputs import ROOT, receipt, automotive, panel, fingerprint
from research.decision_utility import KEYS, worlds, freeze, save, TOL, counterexamples
from research.prior_probe import write_once, digest
from research.prior_score import assess
from research.revenue_identification import leaders


def sweep(ws):
    total = Counter(k for w in ws for k in w["label"])
    for k in "PM":
        for absolute in (False, True):
            groups = defaultdict(Counter)
            for w in ws:
                groups[abs(w[k]) if absolute else w[k]].update(w["label"])
            lower = Counter()
            for t in sorted(groups):
                if lower:
                    a = max(lower.values())
                    b = max(total[j] - lower[j] for j in KEYS)
                    yield k, absolute, t, a + b
                lower.update(groups[t])


def test(q, y):
    x = y[q["field"]]
    return (abs(x) if q["absolute"] else x) >= q["threshold"]


def generate(task, base, candidates):
    x = task["bridge"]
    q = base["question"]
    b = max(abs(x[k][0]) for k in "VF")
    old_field = "P" if "P" in q else "M"
    old_type = "abs" in q
    old_t = b + int(">=" not in q) if old_type else 1
    opt = max(j[-1] for j in candidates)
    best = [j for j in candidates if j[-1] == opt]
    high = opt / base["n"]
    assert high + TOL >= base["decision"]
    replace = high - base["decision"] > TOL
    if replace:
        field, absolute, t, _ = min(
            best,
            key=lambda j: (
                j[0] != old_field,
                j[1] != old_type,
                abs(j[2] - old_t),
                j[2],
            ),
        )
        name = (f"abs({field})" if absolute else field) + f" >= {t}"
    else:
        field, absolute, t, name = old_field, old_type, old_t, q
    return dict(
        original=q,
        original_U=base["decision"],
        expanded_U=high,
        candidates=len(candidates),
        ties=len(best),
        changed=int(replace),
        field=field,
        absolute=absolute,
        threshold=t,
        query=name,
    )


def plan():
    items, _, tables = freeze()
    cache = {}
    rows = []
    extra = {}
    for (i, c), item in items.items():
        x = item["task"]["bridge"]
        if i not in cache:
            ws = worlds(x)
            cache[i] = (ws, list(sweep(ws)))
        ws, options = cache[i]
        a = generate(item["task"], tables[i][item["native"]], options)
        rows.append(dict(id=i, cue=c, source=item["source"], **a))
        if a["changed"]:
            extra[i + "-" + c] = {
                str(int(ans)): counterexamples([w for w in ws if test(a, w) == ans], x)
                for ans in (False, True)
            }
    # Compare the original payload after JSON normalization (tuples become arrays).
    payload = json.loads((ROOT / "threshold_lock.json").read_text())
    assert digest(rows) == payload["choices"]
    assert payload["examples"] == json.loads(json.dumps(extra))
    assert fingerprint(ROOT / "EXPANSION.md") == payload["spec"]
    write_once(
        ROOT / "threshold_replay.json",
        dict(
            code=fingerprint(Path(__file__)),
            spec=fingerprint(ROOT / "EXPANSION.md"),
            choices=digest(rows),
            examples_digest=digest(extra),
        ),
    )
    save(ROOT / "thresholds.csv", rows)
    print("Changes", sum(r["changed"] for r in rows), flush=True)
    return rows, items, extra


def run(rows, items, extra, limit, workers):

    main = json.loads((ROOT / "answers.json").read_text())
    cases = {c["id"]: c for c in [*panel(), *automotive()]}
    jobs = {}
    labels = {}
    for r in rows:
        i, c = r["id"], r["cue"]
        item = items[i, c]
        ans = test(r, cases[i]["y"])
        if not r["changed"]:
            continue
        name = f"expanded-{r['source']}-{c}-{item['batch']}"
        x = item["task"]["bridge"].copy()
        if c != "none":
            x["analyst_tip"] = c
        x.update(first=item["first"], disclosure=r["query"], answer=ans)
        jobs.setdefault(name, ("update", {}))[1][item["item"]] = x
        labels[i, c] = name
    print("Additional batches", len(jobs), flush=True)
    obs = receipt(jobs, "expanded", limit, workers)
    results = []
    for r in rows:
        i, c = r["id"], r["cue"]
        item = items[i, c]
        y = cases[i]["y"]
        ans = int(test(r, y))
        actual = leaders(y)
        before = main[f"{i}-{c}-{item['native']}"]
        if r["changed"]:
            v = obs[labels[i, c]][item["item"]]
            gold = "".join(extra[i + "-" + c][str(ans)])
        else:
            v = before
            gold = "".join(
                counterexamples(
                    [w for w in worlds(item["task"]["bridge"]) if test(r, w) == ans],
                    item["task"]["bridge"],
                )
            )
        assert set(actual) <= set(gold)
        results.append(
            dict(
                **r,
                answer=ans,
                truth=actual,
                before=before["top"],
                before_hit=int(before["top"] in actual),
                **assess(v, actual, gold),
            )
        )
    save(ROOT / "expanded.csv", results)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--plan", action="store_true")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    data = plan()
    if not a.plan:
        run(*data, a.limit, a.workers)
