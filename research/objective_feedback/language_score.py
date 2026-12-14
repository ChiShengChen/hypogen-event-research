"""Offline replay and scoring, including every synthetic problem and raw response."""

from itertools import product
import numpy as np
from language import call, cases, ARMS_LM, NAMES, decode, FEATURES
from experiment import grammar
from score import save


def encode(h):
    return (
        "invalid"
        if h is None
        else "".join(("+" if v > 0 else "-") + j for j, v in zip(FEATURES, h) if v != 0)
    )


def top(z):
    k = np.argsort(-np.abs(z), kind="stable")[:3]
    h = np.zeros(12, int)
    h[k] = np.where(z[k] < 0, -1, 1)
    return h


def main():
    pool = grammar().numpy()
    rows = []
    use = []
    methods = ["initial", *ARMS_LM, "marginal", "projected", "enumeration"]
    for p, tasks in enumerate(cases()):
        first = call(p, "initial")
        rec = {"initial": first}
        for arm in ARMS_LM:
            rec[arm] = call(p, arm, first["answer"])
        for k, record in rec.items():
            u = record["usage"]
            use.append(
                dict(
                    packet=p,
                    arm=k,
                    seconds=record["elapsed"],
                    input_tokens=u["input_tokens"],
                    cached=u.get("cached_input_tokens"),
                    output_tokens=u["output_tokens"],
                )
            )
        for key, (X, y, h) in zip(NAMES, tasks):
            answers = {m: decode(r["answer"][key]) for m, r in rec.items()}
            h0 = answers["initial"]

            def rss(v):
                return int(np.sum((y - X @ v) ** 2))

            answers["marginal"] = top(X.T @ y)
            answers["projected"] = top(12 * h0 + X.T @ (y - X @ h0))
            answers["enumeration"] = pool[
                np.argmin(np.sum((X @ pool.T - y[:, None]) ** 2, 0))
            ]
            for m, v in answers.items():
                valid = v is not None
                chosen = v if valid and rss(v) < rss(h0) else h0
                rows.append(
                    dict(
                        packet=p,
                        task=key,
                        method=m,
                        truth=encode(h),
                        proposal=encode(v),
                        valid=int(valid),
                        hit=int(np.array_equal(v, h)),
                        first_hit=int(np.array_equal(h, h0)),
                        new=int(valid and not np.array_equal(v, h0)),
                        rss=rss(v) if valid else None,
                        excess=int(((v - h) ** 2).sum()) if valid else 12,
                        selected=encode(chosen),
                        selected_hit=int(np.array_equal(chosen, h)),
                        selected_excess=int(((chosen - h) ** 2).sum()),
                    )
                )
    save("language_rows", rows)
    save("usage", use)
    summary = []
    hits = {}
    for m in methods:
        group = [r for r in rows if r["method"] == m]
        assert len(group) == 48

        def col(key):
            return np.array([r[key] for r in group])

        ok = col("hit")
        hits[m] = ok.reshape(12, 4)
        summary.append(
            dict(
                arm=m,
                n=len(group),
                valid=sum(col("valid")),
                raw_hit=ok.sum(),
                raw_pct=100 * ok.mean(),
                new=sum(col("new")),
                repaired=sum(ok * (1 - col("first_hit"))),
                broken=sum((1 - ok) * col("first_hit")),
                excess=col("excess").mean(),
                selected_hit=sum(col("selected_hit")),
                selected_excess=col("selected_excess").mean(),
                input_tokens=sum(r["input_tokens"] for r in use if r["arm"] == m),
                output_tokens=sum(r["output_tokens"] for r in use if r["arm"] == m),
            )
        )
    save("language_summary", summary)
    contrasts = []
    flips = np.array(list(product([-1, 1], repeat=12)))
    draws = np.random.default_rng(71353).integers(12, size=(10000, 12))
    for m in ["score", "self", "permuted", "static", "initial", "projected"]:
        z = (hits["gradient"] - hits[m]).sum(1)
        pvalue = (np.abs(flips @ z) >= abs(z.sum())).mean()
        lo, hi = np.percentile(z[draws].mean(1) * 25, [2.5, 97.5])
        contrasts.append(
            dict(
                control=m,
                difference_pp=z.mean() * 25,
                lo=lo,
                hi=hi,
                flip_p=pvalue,
                packet_counts=z.tolist(),
            )
        )
    save("language_contrasts", contrasts)


if __name__ == "__main__":
    main()
