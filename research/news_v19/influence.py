"""Post-score diagnostics. No revised predictor, adjustment or relabeling."""

from statistics import mean
import json
from .trial import read
from .score import verified, predict, selection, packet, MODES, loss


def diagnostics():
    data, labels, raw, decoded = verified()
    results = read("results.json")
    out = {}
    for mode in MODES:
        d = results[mode]
        groups = d["issuers"]
        out[mode] = {
            t: mean(x["sol"] - x["astra19"] for k, x in groups.items() if k != t)
            for t in groups
        }
    rows = results["price"]["rows"]
    r = max(rows, key=lambda r: r["scores"]["astra19"] - r["scores"]["sol"])
    f = packet(data[r["symbol"]], r["i"])
    ids = selection(r, raw, "price")
    answers = {k: [decoded[key][r["pos"]] for key in v] for k, v in ids.items()}
    d, bad, meta = predict(f, answers)
    x = meta["astra19"]

    def tails(dist):
        return dict(
            crps=loss(dist, r["y"]),
            min=min(y for p, y in dist),
            max=max(y for p, y in dist),
            extreme_mass=sum(p for p, y in dist if y < 50 or y > 200),
        )

    out["largest_loss"] = dict(
        symbol=r["symbol"],
        cut=r["cut"],
        actual=r["y"],
        weight=x["weight"],
        paired=tails(x["paired"]),
        product=tails(x["product"]),
    )
    return out


if __name__ == "__main__":
    print(json.dumps(diagnostics(), indent=2))
