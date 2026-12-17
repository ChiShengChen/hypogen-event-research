"""Freeze product predictions and identical-input counterfactuals before the scorer reads any labels."""

import json
from decimal import localcontext
from pathlib import Path

from research.industry.forecast.v24 import study as old
from research.industry.forecast.v26 import study as previous
from research_app import active_forecast as active
from research_app import adaptive_routing as route
from research_app import economic_forecast as econ
from research_app import historical_sec as sec
from research_app import sequential_forecast as seq
from research_app.earnings_baseline import fmt
from research_app.enrichment import digest

HERE = Path(__file__).resolve().parent
LOCK = HERE / "locked.json"


def save(path, data):
    """One auditable record per line, keeping the large case files diffable."""

    def dump(obj):
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))

    sections = [f'  "{k}": {dump(value)}' for k, value in data.items() if k != "cases"]
    records = [f'    "{key}": {dump(row)}' for key, row in data["cases"].items()]
    sections.append('  "cases": {\n' + ",\n".join(records) + "\n  }")
    path.write_text("{\n" + ",\n".join(sections) + "\n}\n", encoding="utf-8")


def request(raw):
    req = active.Request(strategy="v27", snapshot=raw, pool=old.pool_for(raw["issuer"]))
    cutoff = req.snapshot.quarters[-1].published
    context = active.context(active.visible(req, cutoff), cutoff, None)
    return req, cutoff, context


def point(model):
    return fmt(seq.eps(model))


def case(raw, prior, archive):
    req, cutoff, context = request(raw)
    event, prev, base, history = context
    if (
        prior["cutoff"] != cutoff.isoformat()
        or prior["snapshot"] != digest(raw)
        or archive["input_sha256"] != digest(raw)
    ):
        raise ValueError("Changed input snapshot or event")
    baseline = active.predict(req.model_copy(update={"strategy": "v24"}), cutoff)
    if digest(baseline) != prior["trace"] or list(baseline["observed"]) != prior["models"]["v24"]["order"]:
        raise ValueError("V24 trace mismatch")
    adaptive = active.predict(req, cutoff)
    order = list(adaptive["observed"])
    before = list(baseline["observed"])
    if max(len(before), len(order)) > 2 or not order or order[0] != "revenue":
        raise ValueError("Budget or policy mismatch")
    samples, fit, beta = econ.training_set(req, cutoff, event, history)
    replay = route.Replay(samples, req.snapshot.issuer, fit["industry"], event.filed)

    def same_inputs(keys, detect):
        # A failed probe is paid, but its unavailable or invalid signal cannot replace the last estimate.
        changes, result = {}, None
        for k in keys:
            x = seq.signal(event, prev, k)[0]
            if x is not None:
                attempt = replay.predict(base, prev.revenue, changes | {k: x}, beta, detect=detect)
                if attempt is not None:
                    result = attempt
                    changes[k] = x
        return result

    def v24_on(keys):
        changes = {}
        for k in keys:
            x = seq.signal(event, prev, k)[0]
            if x is not None and econ.model(base, changes | {k: x}, beta) is not None:
                changes[k] = x
        return econ.model(base, changes, beta)

    routed = same_inputs(before, False)
    shifted = same_inputs(before, True)
    experts = routed["candidates"]
    if point(experts["elasticity"]) != baseline["rows"]["eps"]["revised"]:
        raise ValueError("V24 does not match its same-input expert")
    if point(same_inputs(order, True)["inputs"]) != adaptive["rows"]["eps"]["revised"]:
        raise ValueError("V27 route does not match the product")
    # The fixed controls and the three-field probe never feed into either policy.
    one = ["revenue"]
    full = list(sec.PARENTS)
    v26 = archive["models"]
    predictions = {
        "v24": point(experts["elasticity"]),
        "carry_at_v24": point(experts["carry"]),
        "history_at_v24": point(experts["history"]),
        "blend_at_v24": point(routed["inputs"]),
        "shift_at_v24": point(shifted["inputs"]),
        "v24_at_v27": point(v24_on(order)),
        "v27": adaptive["rows"]["eps"]["revised"],
        "v24_one": baseline["steps"][0]["after"],
        "v27_one": adaptive["steps"][0]["after"],
    }
    orders = {
        k: one if k.endswith("_one") else order if k in ("v24_at_v27", "v27") else before for k in predictions
    }
    review = econ.share_review(event.shares, base.shares, base.net)["review"]
    if review != bool(archive["gaps"]) or predictions["v24"] != v26["v24"]:
        raise ValueError("Changed comparability or frozen EPS")
    if not review:
        for k in ("v26_median", "v26_mean"):
            predictions[k], orders[k] = v26[k], full
    stats = same_inputs(full, True)["nodes"]
    probs = {k: fmt(stats[k]["probability"]) for k in full}
    flags = {k: n["flags"] for k, n in adaptive["routing"]["nodes"].items() if n["flags"]}
    return {
        "cik": req.snapshot.cik,
        "as_of": cutoff.isoformat(),
        "input": digest(raw),
        "trace": digest(adaptive),
        "review": review,
        "eps": predictions,
        "order": orders,
        "flags": flags,
        "failed": {
            k: [s["driver"] for s in r["steps"] if not s["applied"]]
            for k, r in (("v24", baseline), ("v27", adaptive))
        },
        "probabilities": probs,
        "weights": adaptive["routing"]["weights"],
        "stop": adaptive["stop_code"],
        "target": adaptive["target_eps"],
        "verdict": {k: r["verdict"] for k, r in [("v24", baseline), ("v27", adaptive)]},
        "next_gain": adaptive["steps"][1]["ranking"][0]["net_eps"] if len(order) > 1 else None,
    }


def checked(lock):
    if digest(lock["cases"]) != lock["fingerprint"]:
        raise ValueError("Changed forecast fingerprint")
    return lock["cases"]


def build():
    rows = {}
    v26 = checked(old.read(previous.LOCK))
    with localcontext() as ctx:
        ctx.prec = 60
        for panel in old.PANELS24:
            prior = checked(old.read(old.HERE / panel / "locked.json"))
            data = old.read(previous.source(panel) / "inputs.json")["cases"]
            if prior.keys() != data.keys():
                raise ValueError("Changed cohort")
            for ticker, raw in data.items():
                key = panel + "/" + ticker
                if ticker != raw["issuer"]:
                    raise ValueError("Ticker mismatch")
                rows[key] = case(raw, prior[ticker], v26[key])
            print(panel, len(rows), flush=True)
    if rows.keys() != v26.keys() or len(rows) != 97 or sum(r["review"] for r in rows.values()) != 3:
        raise ValueError("Changed cohort or share flags")
    return {"fingerprint": digest(rows), "cases": rows}


def verify():
    fresh = build()
    if fresh != old.read(LOCK):
        raise ValueError("Original forecasts changed")
    return fresh


if __name__ == "__main__":
    result = build()
    if LOCK.exists() and result != old.read(LOCK):
        raise ValueError("Refusing to replace the original forecasts")
    save(LOCK, result)
    print(result["fingerprint"])
