"""Post-hoc RPS decomposition. No new issuer-specific fits or changes to the primary replay."""

from collections import defaultdict
from csv import DictReader
from statistics import mean
from research.historical_covariance import (
    ROOT,
    HISTORY,
    observations,
    read,
    save,
    score,
    write_csv,
    sp,
    paired,
)


def parts(prob, stance):
    lo, base, hi = prob
    target = {"bear": -1, "base": 0, "bull": 1}[stance]
    base_loss = (base - int(target == 0)) ** 2 / 4
    direction_loss = (hi - lo - target) ** 2 / 4
    rps = score.score_prob(prob, stance)["rps"]
    if abs(rps - base_loss - direction_loss) > 1e-12:
        raise ValueError("inconsistent RPS")
    q = hi / (hi + lo) if hi + lo else None
    return dict(
        conditional_up=q,
        brier=None if not target or q is None else (q - int(target == 1)) ** 2,
        below=lo,
        within=base,
        above=hi,
        base_loss=base_loss,
        direction_loss=direction_loss,
        rps=rps,
    )


def rebase(prob, base):
    """Preserve the conditional odds of upper versus lower when replacing the base rate."""
    lo, _, hi = prob
    p = hi / (hi + lo) if hi + lo else 0.5
    return [(1 - base) * (1 - p), base, (1 - base) * p]


def diagnostics(events, rows, observed):
    groups = defaultdict(dict)
    for r in rows:
        groups[r["key"]][r["method"]] = r
    shifts = {r.key: float(r.weights @ r.x) for r in observed}
    result = []
    for k, event in events.items():
        peers = event["fit"]["peers"]
        n = sum(abs(shifts[i]) <= float(sp.BAND) for i in peers)
        base = (n + 0.5) / (len(peers) + 1)
        probs = {
            m: [float(r[z]) for z in ("below", "within", "above")]
            for m, r in groups[k].items()
        }
        probs["peer"] = rebase([0.5, 0, 0.5], base)
        for m in ("direct", "fixed", "history"):
            if m in probs:
                probs[m + "_rebased"] = rebase(probs[m], base)
        actual = groups[k]["history"]["actual"]
        for m, prob in probs.items():
            result.append(
                dict(
                    key=k,
                    issuer=event["issuer"],
                    panel=event["panel"],
                    actual=actual,
                    method=m,
                    peer_base=n,
                    peer_n=len(peers),
                    **parts(prob, actual)
                )
            )
    return result


def summarize(rows):
    summaries = {}
    for panel in ("transfer", "development", "rolling"):
        data = [r for r in rows if r["panel"] == panel]
        metrics = {}
        for method in dict.fromkeys(r["method"] for r in data):
            group = [r for r in data if r["method"] == method]
            metrics[method] = {
                k: mean(r[k] for r in group)
                for k in ("within", "base_loss", "direction_loss", "rps")
            }
            briers = [r["brier"] for r in group if r["brier"] is not None]
            metrics[method]["brier"] = mean(briers) if briers else None
        summaries[panel] = dict(
            methods=metrics,
            comparisons={
                m: paired(data, m, "peer")
                for m in ("fixed", "history", "fixed_rebased", "direct_rebased")
                if m in metrics
            },
        )
        if panel != "rolling":
            outside = [r for r in data if r["actual"] != "base"]
            summaries[panel]["conditional"] = {
                name: {
                    m: paired(subset, m, "direct", "brier")
                    for m in ("history", "fixed")
                }
                for name, subset in (
                    ("all", outside),
                    ("without_NVDA", [r for r in outside if r["issuer"] != "NVDA"]),
                )
                if name == "all" or panel == "transfer"
            }
    return summaries


def main():
    with (ROOT / "scores.csv").open(encoding="utf-8") as src:
        rows = diagnostics(
            read(ROOT / "forecasts.json"),
            list(DictReader(src)),
            observations(read(HISTORY)),
        )
    write_csv(ROOT / "decomposition.csv", rows)
    summary = summarize(rows)
    save(ROOT / "decomposition.json", summary)
    for p, v in summary.items():
        print(p, "within, base loss, directional loss, RPS")
        for m, r in v["methods"].items():
            if m not in ("raw", "strong", "correlation", "scale", "clipped"):
                print(m, *[round(x, 5) for x in r.values()])


if __name__ == "__main__":
    main()
