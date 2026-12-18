"""Reproduce the old panel and delete precisely the same historical observations as V27."""

import argparse
from decimal import localcontext
from pathlib import Path

from .. import stability
from ..lock import LOCK, checked, digest, econ, old, previous, request, save
from .experiment import forecast

HERE = Path(__file__).resolve().parent
PRED = HERE / "development.json"
STRESS = HERE / "omissions.json"


def run():
    original = checked(old.read(LOCK))
    fixed = old.read(stability.FILE)["cases"]
    results, trials = {}, {}
    with localcontext() as ctx:
        ctx.prec = 60
        for panel in old.PANELS24:
            for ticker, raw in old.read(previous.source(panel) / "inputs.json")["cases"].items():
                key = panel + "/" + ticker
                req, cutoff, context = request(raw)
                row = forecast(req, cutoff)
                if row["trace"]["v27"] != original[key]["trace"] or any(
                    row["eps"][k] != original[key]["eps"][k] for k in ("v24", "v27", "v24_one", "v27_one")
                ):
                    raise ValueError("Changed V27 trace " + key)
                row["review"] = original[key]["review"]
                results[key] = row
                if row["review"]:
                    continue
                samples, fit, _ = econ.training_set(req, cutoff, context[0], context[3])
                trials[key] = {}
                for s in samples:
                    if s.issuer != ticker:
                        continue
                    date = s.event.end.isoformat()
                    model = stability.trial(
                        req.model_copy(update={"adoption": "adaptive"}), context, samples, fit["industry"], s
                    )["v27"]
                    if model["order"] != fixed[key][date]["v27"]["order"]:
                        raise ValueError("Deletion changed the purchased fields")
                    trials[key][date] = {"adaptive": model}
                if trials[key].keys() != fixed[key].keys():
                    raise ValueError("Changed omissions")
            print(panel, len(results), flush=True)
    n = sum(map(len, trials.values()))
    if results.keys() != original.keys() or trials.keys() != fixed.keys() or n != 598:
        raise ValueError("Panel mismatch")
    fingerprint = digest(results)
    return {
        PRED: dict(fingerprint=fingerprint, cases=results),
        STRESS: dict(
            lock=fingerprint,
            trials=n,
            summary=stability.summarize(trials, results, ("adaptive",)),
            cases=trials,
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["save", "verify"])
    args = parser.parse_args()
    for path, data in run().items():
        if path.exists() or args.action == "verify":
            if data != old.read(path):
                raise ValueError("Changed " + path.name)
        else:
            save(path, data)
        print(path.name, data.get("summary", data.get("fingerprint")))
