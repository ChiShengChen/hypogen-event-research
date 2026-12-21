"""Post-hoc only. Recheck paths against the same data, without rerunning writers."""

from research.hypogen2.reasoning_r2.sources import read
from research.hypogen2.reasoning_r3.pipeline import require_same
from research_app.contrast_review import review

from . import lock, packets, policies
from .pipeline import save


def audit(root, verify=True):
    details, obs, hidden = [
        read(root / f"{x}.json") for x in ("details", "public", "secret")
    ]
    flags = {}
    totals = {}
    for arm in packets.ARMS:
        traces = {}
        for k, item in details["sim"].items():
            response = item[arm]
            x = obs[k]
            a = response["actions"]
            r = response["waves"][-1]
            projected = details["machines"][k]["choices"]["adaptive"]
            evidence = policies.acquired(x, hidden[k], a)
            traces[k] = {
                "first": a[:1] == projected[:1],
                "same": sorted(a) == sorted(projected),
                "check": review(evidence, x["deploy"], r[:2], r[2:4]) if r else [],
            }
        flags[arm] = traces
        reports = [v for t in traces.values() for v in t["check"]]
        totals[arm] = {
            "matched_first": sum(t["first"] for t in traces.values()),
            "matched_pair": sum(t["same"] for t in traces.values()),
            "extrapolated": sum(v["extrapolation"] for v in reports),
            "conflict": sum(v["status_conflict"] for v in reports),
            "outside": sum(v["within"] is False for v in reports),
            "midpoint_repair_mae": policies.avg(
                abs(v["suggested"] - hidden[k]["truth"][i])
                for k, t in traces.items()
                for i, v in enumerate(t["check"])
            ),
        }
    totals["trace_digest"] = save(root, "diagnostics.json", flags, verify)
    save(root, "post_hoc.json", totals, verify)
    if verify:
        require_same(totals, lock.HERE / "post_hoc.json")
    return totals
