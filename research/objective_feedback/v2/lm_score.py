"""Strict offline replay. Incomplete packets suppress the primary result."""

from itertools import product
import numpy as np
from trial import SLOTS, KEYS, LETTERS, MODELS, cases, decode, replay, records
from metrics import (
    save,
    common,
    control_row,
    report,
    breakdown,
    grammar,
    solvers,
    rss,
    alternatives,
)


def encode(h):
    return (
        "".join(("+" if v > 0 else "-") + k for k, v in zip(LETTERS, h) if v)
        or "invalid"
    )


def packet_inference(x, alpha):
    assert x.shape == (12,)
    rng = np.random.default_rng(26121503)
    idx = rng.integers(0, 6, size=(20000, 2, 6)) * 2 + np.array([0, 1])[None, :, None]
    lo, hi = np.quantile(x[idx].mean((1, 2)), [alpha / 2, 1 - alpha / 2])
    signs = np.array(list(product([-1, 1], repeat=12)))
    p = (np.abs(signs @ x) >= abs(x.sum()) - 1.0e-10).mean()
    return dict(
        delta_pp=x.mean(),
        lo=lo,
        hi=hi,
        level=1 - alpha,
        flip_sensitivity=p,
        win=int((x > 0).sum()),
        tie=int((x == 0).sum()),
        loss=int((x < 0).sum()),
    )


def collect():
    packs = replay()
    ids = []
    z = []
    labels = []
    props = {k: [] for k in ["D"] + SLOTS}
    costs = []
    for p, packet in packs.items():
        for slot, rec in packet.items():
            u = rec["usage"]
            costs.append(
                dict(
                    packet=p,
                    model=MODELS[p % 2],
                    slot=slot,
                    total_input=u["input_tokens"],
                    cached=u.get("cached_input_tokens", 0),
                    output=u["output_tokens"],
                    seconds=rec["elapsed"],
                )
            )
        for k, (kind, X, Z, y, h) in zip(KEYS, cases()[p]):
            ids.append(dict(packet=p, model=MODELS[p % 2], task=k, domain=kind))
            z.append(np.column_stack((Z, y)))
            labels.append(h)
            for slot in props:
                props[slot].append(decode(packet[slot]["answer"][k]))
    return (
        ids,
        np.stack(z),
        np.stack(labels),
        {k: np.stack(v) for k, v in props.items()},
        costs,
    )


def controls(z, props):
    out = solvers(z, props["D"])
    all_h = grammar()
    X, y = z[:, :, :12], z[:, :, 12:]
    errors = ((X @ all_h.T - y) ** 2).sum(1)
    out["enumeration"] = all_h[errors.argmin(1)]
    return out


def score():
    ids, z, h, props, costs = collect()
    controls_by = controls(z, props)
    raw, all_rows = [], []
    for slot, v in {**props, **controls_by}.items():
        loss = rss(z, v)
        valid = (v != 0).any(-1)
        for i, id_ in enumerate(ids):
            raw.append(
                {
                    **id_,
                    "slot": slot,
                    "truth": encode(h[i]),
                    "proposal": encode(v[i]),
                    "valid": int(valid[i]),
                    "hit": int(np.array_equal(v[i], h[i])),
                    "rss": loss[i] if valid[i] else "",
                    "excess": ((v[i] - h[i]) ** 2).sum() if valid[i] else 12,
                }
            )
    r = common(z, props, h)
    for i, id_ in enumerate(ids):
        for arm, metrics in r.items():
            all_rows.append(
                dict(**id_, policy=arm, **{k: v[i] for k, v in metrics.items()})
            )
    results, components = [], []
    for field, key in (
        [("all", "all"), ("domain", "linear"), ("domain", "product")]
        + [("model", m) for m in MODELS]
        + [("cell", m + "_" + k) for m in MODELS for k in ["linear", "product"]]
    ):
        mask = np.array(
            [
                key == "all"
                or (
                    row["model"] + "_" + row["domain"]
                    if field == "cell"
                    else row[field]
                )
                == key
                for row in ids
            ]
        )
        subset = {a: {k: v[mask] for k, v in m.items()} for a, m in r.items()}
        table = report(subset)
        for m, v in controls_by.items():
            table[m] = control_row(v[mask], h[mask])
        for arm, vals in table.items():
            results.append(dict(subset=key, n=int(mask.sum()), policy=arm, **vals))
        components.append(dict(subset=key, **breakdown(subset)))
    contrasts = []
    per_packet = []
    packet_means = {a: 100 * v["selected"].reshape(12, 8).mean(1) for a, v in r.items()}
    for p in range(12):
        per_packet.append(
            dict(
                packet=p,
                model=MODELS[p % 2],
                **{a: v[p] for a, v in packet_means.items()}
            )
        )
    for a, b in [
        ("GT", "GG"),
        ("GT", "TT"),
        ("raw_G", "raw_C"),
        ("raw_T", "raw_C"),
        ("raw_G", "raw_T"),
        ("fixed_GT", "fixed_GG"),
        ("fixed_GT", "fixed_TT"),
    ]:
        stats = packet_inference(
            packet_means[a] - packet_means[b], 0.025 if a == "GT" else 0.05
        )
        contrasts.append(dict(left=a, right=b, **stats))
    budget = []
    for k, choices in alternatives(list(props)).items():
        if k.startswith("raw_"):
            continue
        expected = {}
        for field in ["total_input", "cached", "output", "seconds"]:
            lookup = {
                s: sum(row[field] for row in costs if row["slot"] == s) for s in props
            }
            expected[field] = np.mean([sum(lookup[t] for t in c) for c in choices])
        budget.append(dict(policy=k, calls_per_packet=len(choices[0]), **expected))
    for name, rows in [
        ("lm_raw", raw),
        ("lm_policy_rows", all_rows),
        ("lm_scores", results),
        ("lm_decomposition", components),
        ("lm_packets", per_packet),
        ("lm_contrasts", contrasts),
        ("lm_usage", costs),
        ("lm_budget", budget),
    ]:
        save(name, rows)
    print("Confirmed superiority:", all(s["lo"] > 0 for s in contrasts[:2]))
    print("Scored slots:", len(costs), "total records:", len(records()))


if __name__ == "__main__":
    score()
