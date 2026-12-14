"""Score each V2 numerical archive independently, conditional on three fixed networks."""

import numpy as np
from metrics import save, common, breakdown, report, solvers, control_row
from numeric import OUT, SLOTS_N, synth, external, REGIMES, SETS


def data(name):
    rec = np.load(OUT / f"{name}.npz")
    pool = dict(zip(SLOTS_N, rec["proposals"].transpose(1, 0, 2, 3).astype(float)))
    if name in REGIMES:
        z, h = synth(name)
        assert np.array_equal(h.numpy(), rec["truth"])
        truth = h.numpy()
        q = None
    else:
        z, x, y, ids, te = external(name)
        assert np.array_equal(ids, rec["ids"]) and np.array_equal(te, rec["te"])
        truth = None
        q = x, y
    z = z.numpy()
    controls = solvers(z, pool["D"])
    for method, h in zip(
        ["topk_torch", "least_squares", "enumeration"], rec["controls"]
    ):
        controls[method] = h
    if name in SETS:
        controls["ridge"] = rec["ridge"]
    return z, pool, truth, q, controls


def main():
    results, details, by_seed, ci = [], [], [], []
    for i, name in enumerate(REGIMES + SETS):
        z, cands, truth, q, ctrl = data(name)
        r = common(z, cands, truth, q)
        metrics = report(r)
        for key, arr in ctrl.items():
            metrics[key] = control_row(arr, truth, q)
        for k, values in metrics.items():
            results.append(dict(dataset=name, episodes=len(z), method=k, **values))
        details.append(dict(dataset=name, **breakdown(r)))
        for method in ["draft", "GG", "GT", "TT", "HH"]:
            for s, acc in zip([101, 202, 303], r[method]["selected"].mean(-1)):
                by_seed.append(
                    dict(dataset=name, seed=s, method=method, selected_pct=100 * acc)
                )
        if name in REGIMES:
            for other in ["GG", "TT", "HH"]:
                x = 100 * (r["GT"]["selected"] - r[other]["selected"]).mean(0)
                rng = np.random.default_rng(49140 + i)
                bs = np.concatenate(
                    [
                        x[rng.integers(len(x), size=(100, len(x)))].mean(1)
                        for _ in range(100)
                    ]
                )
                low, hi = np.percentile(bs, [2.5, 97.5])
                ci.append(
                    dict(dataset=name, control=other, delta_pp=x.mean(), lo=low, hi=hi)
                )
    save("numeric_scores", results)
    save("numeric_decomposition", details)
    save("numeric_checkpoints", by_seed)
    save("numeric_contrasts", ci)


if __name__ == "__main__":
    main()
