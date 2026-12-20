"""Fixed-roster evaluation. Positive effects favor the stated R3 objective."""

from collections import Counter
from random import Random
from statistics import mean

from research.hypogen2.reasoning_r2.score import effect, evaluate
from research_app.dual_objective import NAMES

from .sources import digest, read, truth


def flip(deltas, draws=50000):
    """Two-sided paired randomization test on mean error improvement."""
    if not deltas:
        return None
    live = [x for x in deltas if x != 0]
    threshold = abs(sum(live)) - 1e-12
    if threshold <= 0:
        return 1.0
    rng = Random(3103)
    exceed = 0
    for _ in range(draws):
        exceed += abs(sum(x if rng.getrandbits(1) else -x for x in live)) >= threshold
    return (exceed + 1) / (draws + 1)


def holm(p1, p2):
    if p1 is None or p2 is None:
        return [None, None]
    low = min(1.0, 2 * min(p1, p2))
    high = max(low, p1, p2)
    return [low, high] if p1 <= p2 else [high, low]


def adjudicate(pred, target):
    d = pred["decision"] if pred else None
    policies = {a: a for a in NAMES}
    if d:
        policies.update(pred["r2"], **d["picks"])
        winners, result = evaluate(
            {"ranking": {"cards": d["candidates"]}}, target, pred["base"]
        )
        policies["oracle"] = (
            min(NAMES, key=lambda n: result(n)["loss"]) if winners else None
        )
        metrics = {a: result(n) for a, n in policies.items()}
    else:
        winners = []
        metrics = {
            a: {"method": None, "hit": 0, "joint": 0, "loss": None}
            for a in (*NAMES, "expected", "robust", "hit", "error", "oracle")
        }
    return {
        "winners": winners,
        "metrics": metrics,
        "different": bool(d and d["different"]),
    }


def averages(rows):
    if not rows:
        return {}
    out = {}
    for name in rows[0]["metrics"]:
        items = [r["metrics"][name] for r in rows]
        errors = [v["loss"] for v in items if v["loss"] is not None]
        out[name] = {
            "n": len(rows),
            "scored": len(errors),
            "first": sum(v["hit"] for v in items),
            "joint": sum(v["joint"] for v in items),
            "mean_loss": round(mean(errors), 7) if errors else None,
        }
    return out


def compare(rows, hit_control, error_control):
    m = [r["metrics"] for r in rows]
    hits = [r["hit"]["hit"] - r[hit_control]["hit"] for r in m]
    errors = [
        r[error_control]["loss"] - r["error"]["loss"]
        for r in m
        if r[error_control]["loss"] is not None and r["error"]["loss"] is not None
    ]
    loss_result = effect(errors)
    if loss_result:
        loss_result["sign_p"] = loss_result.pop("p")
        loss_result["p"] = flip(errors)
    return {"hit": effect(hits), "error": loss_result}


def summarize(rows, primary):
    tests = compare(rows, "carry", "robust")
    if primary:
        h, e = tests.values()
        tests["holm_hit"], tests["holm_error"] = holm(
            h["p"] if h else None, e["p"] if e else None
        )
    different = [r for r in rows if r["different"]]
    available = [r for r in rows if r["winners"]]
    calibration = {}
    if available:
        for name in ("hit", "error"):
            options = [
                r["prediction"]["decision"]["candidates"][r["metrics"][name]["method"]]
                for r in available
            ]
            calibration[name] = {
                k: round(mean(o[k] for o in options), 7)
                for k in ("win_probability", "expected_loss_pct")
            }
        calibration["multiclass_brier"] = round(
            mean(
                sum(
                    (v["win_probability"] - int(k in r["winners"]) / len(r["winners"]))
                    ** 2
                    for k, v in r["prediction"]["decision"]["candidates"].items()
                )
                for r in available
            ),
            7,
        )
    return {
        "roster": len(rows),
        "observed": len(available),
        "missing_target": sum(not r["target"] for r in rows),
        "missing_prediction": sum(not r["prediction"] for r in rows),
        "ties": sum(len(r["winners"]) > 1 for r in rows),
        "metrics": averages(rows),
        "vs_controls": tests,
        "between_heads": compare(rows, "error", "hit"),
        "different": len(different),
        "when_different": averages(different),
        "choices": {
            a: dict(Counter(r["metrics"][a]["method"] for r in rows if r["prediction"]))
            for a in ("hit", "error")
        },
        "estimates_on_scored": calibration,
    }


def score(root):
    audit = read(root / "audit.json")
    selected = {r["cik"]: r["ticker"] for r in audit if r["status"] == "eligible"}
    summary = {
        "screen": dict(Counter(r["status"] for r in audit)),
        "no_catalogue_match": sum(
            r["strict"] and r["status"] == "eligible" for r in audit
        ),
    }
    details = {}
    for q in (2, 3):
        predictions = read(root / f"q{q}.json")
        targets = read(root / f"targets{q}.json")
        if (
            not selected
            or set(predictions) != set(selected)
            or set(targets) != set(selected)
        ):
            raise ValueError("cohort drift")
        rows = []
        for cik, ticker in sorted(selected.items()):
            pred, y = predictions[cik], targets[cik]
            if y and not truth({f"2026Q{q}": y}, 2026, q):
                raise ValueError("late outcome")
            rows.append(
                {
                    "cik": cik,
                    "ticker": ticker,
                    "prediction": pred,
                    "target": y,
                    **adjudicate(pred, y),
                }
            )
        details[f"q{q}"] = rows
        results = summarize(rows, q == 2)
        results["lock"] = digest((root / f"q{q}_lock.json").read_bytes())
        results["targets"] = digest((root / f"targets{q}.json").read_bytes())
        summary[f"q{q}"] = results
    return summary, details
