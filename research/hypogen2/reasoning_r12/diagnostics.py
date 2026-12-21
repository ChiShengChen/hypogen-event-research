"""Post-unmasking sensitivity checks. No change to sealed responses or judges."""

from research.hypogen2.reasoning_r2.sources import read
from research.hypogen2.reasoning_r3.pipeline import require_same
from research_app.experiment_partner import evidence, negotiate
from research_app.verified_contrasts import inspect_claim, verify

from . import lock, packets
from .evaluation import mean
from .pipeline import save


def diagnostic(root, verify_run=True):
    obs = read(root / "public.json")
    h = read(root / "secret.json")
    details = read(root / "details.json")
    output = {}
    for arm in packets.ARMS:
        traces = []
        bounded = []
        guesses = []
        for k, both in details["writers"].items():
            item = both[arm]
            x = obs[k]
            p = item["proof"]
            verify(evidence(x, item["readings"])[0], x["deploy"], x["cuts"], p)
            first = item["answers"][0]
            response = item["answers"][-1]
            if not first or not response:
                continue
            v = negotiate(x, [], first[:2])
            raw = item["proposal"]["identified"]
            full = item["repaired_pair"]["identified"]
            for i, y in enumerate(response[3:5]):
                destination = guesses if p["intervals"][i] is None else bounded
                destination.append(abs(y - h[k]["effects"][i]))
            guard = inspect_claim(p, response[:3], response[3:5])
            traces.append(
                {
                    "intervened": v["reason"] != "accepted",
                    "first": v["pick"] != first[0],
                    "gain": round(3 * (full - raw)),
                    "conflicts": len(guard["conflicts"]),
                    "outside": len(guard["outside"]),
                }
            )
        output[arm] = {
            "n": len(traces),
            **{
                name: sum(r[name] for r in traces)
                for name in ("intervened", "first", "gain", "conflicts", "outside")
            },
            "improved": sum(r["gain"] > 0 for r in traces),
            "worse": sum(r["gain"] < 0 for r in traces),
            "constrained_n": len(bounded),
            "constrained_mae": mean(bounded),
            "extrapolated_n": len(guesses),
            "extrapolated_mae": mean(guesses),
        }
    save(root, "post_hoc.json", output, verify_run)
    if verify_run:
        require_same(output, lock.HERE / "post_hoc.json")
    return output
