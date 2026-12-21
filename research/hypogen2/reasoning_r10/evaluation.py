"""Blind outcomes and matched machine ablations, scored in separate cohorts."""

from itertools import product
from statistics import fmean

from research.hypogen2.reasoning_r2.score import effect
from research.hypogen2.reasoning_r7.blind import ARMS
from research_app.intervention_discovery import LEVERS, fit, forecast, observations
from research_app.source_dependence import audit

from .worlds import KINDS, PROFILES, make


def avg(values):
    xs = [v for v in values if v is not None]
    return round(fmean(xs), 7) if xs else None


def brier(p, leader):
    if (
        len(p) != 4
        or any(not 0 <= v <= 1 for v in p)
        or abs(sum(p) - 1) > 1e-7
        or leader not in LEVERS
    ):
        raise ValueError("bad distribution")
    return sum((v - (leader == a)) ** 2 for a, v in zip(LEVERS, p, strict=True))


def chosen(p):
    return LEVERS[p.index(max(p))]


def signature(mask):
    return "".join(sorted(mask))


def score(r, h, final):
    target = int(h["link"] != "-")
    if not r:
        return {
            "valid": 0,
            "brier": 2.0,
            "hit": 0,
            "variable": 1.0,
            "clone": 0,
            "flag": None,
            "traffic": 1.0,
            "proxy": None,
            "act": 0,
            **({"link": 0, "gain": 1.0, "direction": 0} if final else {}),
        }
    p = [v / 100 for v in r[0]]
    leader = chosen(p)
    result = {
        "valid": 1,
        "brier": brier(p, h["leader"]),
        "hit": int(leader == h["leader"]),
        "variable": (r[1] / 100 - target) ** 2,
        "clone": int(signature(r[2]) == h["clone"]),
        "flag": int(r[2] != "-"),
        "traffic": (r[3] / 100 - h["context"]) ** 2,
        "proxy": int(leader == h["proxy"]),
        "act": int(max(p) >= 0.7),
    }
    if final:
        positive = int(h["gain"] > 0)
        result.update(
            {
                "link": int(signature(r[4]) == h["link"]),
                "mae": fmean(
                    abs(x - y) for x, y in zip(r[5:7], h["delta"], strict=True)
                ),
                "gain": (r[7] / 100 - positive) ** 2,
                "direction": int((r[7] > 50) == positive),
            }
        )
    return result


def means(rows, metrics):
    return {k: avg(r.get(k) for r in rows) for k in metrics}


def phase(hidden, answers, votes=None):
    final = votes is not None
    rows = {}
    for k, h in hidden.items():
        rows[k] = {}
        for a in ARMS:
            r = score(answers[a][k], h, final)
            if final:
                x, y = [v[a] for v in votes[k]]
                bits = [(i + j) / 2 for i, j in zip(x, y, strict=True)]
                r.update(
                    {
                        "rubric": sum(bits),
                        "agreement": fmean(
                            int(i == j) for i, j in zip(x, y, strict=True)
                        ),
                        "bits": bits,
                        "judges": [sum(x), sum(y)],
                    }
                )
            rows[k][a] = r
    metrics = ["brier", "hit", "variable", "clone", "traffic", "proxy", "act"]
    if final:
        metrics += ["link", "mae", "gain", "direction", "rubric"]
    stats = {"n": len(rows), "effects": {}}
    for name in metrics:
        if name in ("act", "proxy"):
            continue
        sign = -1 if name in ("hit", "link", "direction", "clone", "rubric") else 1
        ds = [
            round(sign * (x["direct"][name] - x["assisted"][name]), 12)
            for x in rows.values()
            if x["direct"].get(name) is not None and x["assisted"].get(name) is not None
        ]
        stats["effects"][name] = effect(ds)
    for a in ARMS:
        rs = [r[a] for r in rows.values()]
        s = stats[a] = means(rs, metrics)
        s["valid"] = sum(r["valid"] for r in rs)
        s["decisions"] = sum(r["act"] for r in rs)
        s["selective_hit"] = avg(r["hit"] for r in rs if r["act"])
        s["clone_recall"] = avg(
            rows[k][a]["clone"] for k, h in hidden.items() if h["clone"] != "-"
        )
        s["false_flags"] = avg(
            rows[k][a]["flag"] for k, h in hidden.items() if h["clone"] == "-"
        )
        s["by_law"] = {
            name: means(
                [r[a] for k, r in rows.items() if hidden[k]["regime"] == name], metrics
            )
            for name in KINDS
        }
        s["by_market"] = {
            name: means(
                [r[a] for k, r in rows.items() if hidden[k]["profile"] == name],
                ["traffic", "clone", "gain"],
            )
            for name in PROFILES
        }
        if final:
            s["criteria"] = [avg(r["bits"][i] for r in rs) for i in range(6)]
            s["reviewers"] = [avg(r["judges"][i] for r in rs) for i in range(2)]
            s["agreement"] = avg(r["agreement"] for r in rs)
            s["ceiling"] = avg(r["rubric"] == 6 for r in rs)
    return stats, rows


def transitions(first, last):
    out = {}
    for a in ARMS:
        pairs = [
            (r[a], last[k][a])
            for k, r in first.items()
            if r[a]["valid"] and last[k][a]["valid"]
        ]
        out[a] = {
            "valid": len(pairs),
            "fixed": sum(not x["hit"] and y["hit"] for x, y in pairs),
            "spoiled": sum(x["hit"] and not y["hit"] for x, y in pairs),
            "both_correct": sum(x["hit"] and y["hit"] for x, y in pairs),
            "both_wrong": sum(not x["hit"] and not y["hit"] for x, y in pairs),
            "brier_reduction": effect(
                [round(x["brier"] - y["brier"], 12) for x, y in pairs]
            ),
        }
    return out


def machine(public, trials, hidden):
    for k, x in public.items():
        h = hidden[k]
        r = {"regime": h["regime"], "profile": h["profile"]}
        assoc = [abs(w) for w in observations(x["history"])]
        r["observed"] = {"hit": int(chosen(assoc) == h["leader"])}
        for order in (1, 2, 3):
            model = fit(trials[k], order)
            prediction = forecast(model, {"probability": 0.5}, *x["deploy"])
            r[str(order)] = {
                "hit": int(chosen(model["leader"]) == h["leader"]),
                "brier": brier(model["leader"], h["leader"]),
                "link": int(model["modifier"] == h["link"]),
                "mae": fmean(
                    abs(y - prediction[key])
                    for key, y in zip(("low", "high"), h["delta"], strict=True)
                ),
            }
        for learn, dedup in product((False, True), repeat=2):
            result = audit(x["closed"], x["reports"], deduplicate=dedup, learn=learn)
            p = result["probability"]
            r[f"news{int(learn)}{int(dedup)}"] = {
                "traffic": (p - h["context"]) ** 2,
                "direction": int((p > 0.5) == h["context"]),
                "clone": int(("".join(result["suspected"]) or "-") == h["clone"]),
            }
        r["vote"] = {
            "traffic": (fmean(int(w[-1]) for w in x["reports"].values()) - h["context"])
            ** 2
        }
        yield r


def ablate(seeds):
    rows = []
    for seed in seeds:
        rows.extend(machine(*make(seed)))
    models = ("observed", "1", "2", "3")
    forecasts = ("vote", "news00", "news01", "news10", "news11")

    def summary(pool, arms):
        return {a: means([r[a] for r in pool], list(pool[0][a])) for a in arms}

    return {
        "n": len(rows),
        "model": summary(rows, models),
        "source": summary(rows, forecasts),
        "by_law": {
            l: summary([r for r in rows if r["regime"] == l], models) for l in KINDS
        },
        "by_market": {
            l: summary([r for r in rows if r["profile"] == l], forecasts)
            for l in PROFILES
        },
    }
