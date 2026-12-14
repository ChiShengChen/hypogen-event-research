"""Secondary checks, documented separately in DIAGNOSTICS.md."""

import itertools
import numpy as np
from tasks import MODELS, SLOTS, cases, RULES, values, info
from score import MAIN, assess, orders, save, select
from receipts import replay
from decode_text import unpack


def transfer(data):
    # For every target rule re-score the proposals of every source using TARGET support.
    rows = []
    n = len(RULES)
    targets = np.array([values(e)[81:] for _, e in RULES])
    assert all((x != y).sum() >= 1 for x, y in itertools.combinations(targets, 2))
    for model in MODELS:
        for panel in [0, 1]:
            ts = [t for t in cases() if t["panel"] == panel]
            assert len(ts) == n
            candidates = np.array(
                [
                    [values(data[model, t["idx"], k]["answer"]) for k in SLOTS]
                    for t in ts
                ]
            )
            for t in ts:
                y = values(t["expr"])
                loss = ((candidates[:, :, t["tr"]] - y[t["tr"]]) ** 2).sum(-1)
                loss[~np.isfinite(loss)] = np.inf
                withheld = np.ones(len(y), bool)
                withheld[t["tr"]] = False
                hit = (abs(candidates[:, :, withheld] - y[withheld]) <= 1e-9).all(
                    -1
                ) & np.isfinite(loss)
                for p in ["draft"] + MAIN:
                    selected = []
                    oracle = []
                    for order in orders()[p]:
                        idx = np.array([SLOTS.index(s) for s in order])
                        col = idx[loss[:, idx].argmin(1)]
                        selected.append(hit[np.arange(n), col])
                        oracle.append(hit[:, idx].any(-1))
                    sel = np.mean(selected, axis=0)
                    ever = np.mean(oracle, axis=0)
                    i = t["rule"]
                    rows.append(
                        dict(
                            model=model,
                            rule=i,
                            panel=panel,
                            policy=p,
                            own=sel[i],
                            own_coverage=ever[i],
                            reassigned=sel.mean(),
                            reassigned_coverage=ever.mean(),
                            other_sources=(sel.sum() - sel[i]) / (n - 1),
                        )
                    )
    save("reassignment", rows)
    out = []
    for model in ["pooled", *MODELS]:
        for p in ["draft"] + MAIN:
            group = [
                r for r in rows if r["policy"] == p and model in ("pooled", r["model"])
            ]
            vals = {
                k: float(np.mean([r[k] for r in group]))
                for k in (
                    "own",
                    "own_coverage",
                    "reassigned",
                    "reassigned_coverage",
                    "other_sources",
                )
            }
            bound = (1 if p == "draft" else 3) / n
            assert vals["reassigned"] <= vals["reassigned_coverage"] + 1e-10
            assert vals["reassigned_coverage"] <= bound + 1e-10
            out.append(dict(model=model, policy=p, uniform_ceiling=bound, **vals))
    save("transfer", out)


def truncation(data):
    results = []
    for model in MODELS:
        for limit in [8, 12, 16, 24]:
            hits = {p: [] for p in MAIN}
            for t in cases():
                a = {}
                for s in SLOTS:
                    r = data[model, t["idx"], s]
                    r = {
                        **r,
                        "pieces": r["pieces"][:limit],
                        "output": r["output"][:limit],
                    }
                    a[s] = assess(t, unpack(r)["answer"])
                for p in MAIN:
                    hits[p].append(
                        np.mean([a[select(a, order)]["exact"] for order in orders()[p]])
                    )
            for p, v in hits.items():
                results.append(
                    dict(model=model, limit=limit, policy=p, exact=np.mean(v))
                )
    save("truncation", results)


def costs(data):
    results = []
    for k in MODELS:
        same = unchanged = 0
        for t in cases():
            i = t["idx"]
            draft = data[k, i, "D"]["answer"]
            _, _, vectors = info(t, draft)
            same += int(data[k, i, "G1"]["pad"] == data[k, i, "P1"]["pad"])
            unchanged += int(np.array_equal(vectors["G"], vectors["P"]))
        for channel in "DFCGPT":
            rows = [
                row
                for (m, _, s), row in data.items()
                if m == k and s.startswith(channel)
            ]
            results.append(
                dict(
                    model=k,
                    channel=channel,
                    calls=len(rows),
                    native_inputs=sum(len(r["input"]) for r in rows),
                    sampled_outputs=sum(len(r["output"]) for r in rows),
                    mean_padding=np.mean([r["pad"] for r in rows]),
                    mean_expression=np.mean([r["used"] for r in rows]),
                    at_limit=sum(r["stop"] == "limit" for r in rows),
                    GP_same_length_panels=same,
                    GP_unchanged_panels=unchanged,
                )
            )
    save("costs", results)


if __name__ == "__main__":
    d = replay()
    transfer(d)
    truncation(d)
    costs(d)
