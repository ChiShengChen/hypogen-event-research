"""Opt-in exclusion guidance and descriptive diagnostics for the six-case trial."""

from collections import Counter

INSTRUCTION = (
    "\nBefore assigning ruled_out, identify the exact necessary condition of the claim "
    "and cite the visible evidence that contradicts it, in the existing reason and "
    "evidence_ids. Distinguish whether the target asks what a specified document "
    "disclosed or whether an event occurred. Silence about a transaction generally "
    "leaves its occurrence unresolved. Explicit counterevidence can rule a claim out; "
    "apply supported when the visible evidence establishes the claim. Preserve the "
    "original target, time, entity and scope."
)


def _rate(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "rate": numerator / denominator if denominator else None}


def diagnostics(measured, replays, rounds):
    """Consume native final target states and native, fixed-denominator review scores."""
    exclusion = {}
    for arm, replay in replays.items():
        counts = Counter((target["reference_status"], target["status"])
                         for case in replay["final_task_scores"].values()
                         for target in case["targets"].values())
        totals = Counter()
        for (reference, _), count in counts.items():
            totals[reference] += count
        exclusion[arm] = {
            "unresolved_to_ruled_out": _rate(counts["unresolved", "ruled_out"], totals["unresolved"]),
            "ruled_out_recall": _rate(counts["ruled_out", "ruled_out"], totals["ruled_out"]),
        }

    quality = {(r["case_id"], r["round"], r["arm"]): r["initial_quality_mean"]
               for r in measured["case_scores"]}
    dispersion = {}
    for case_id in measured["fixed_denominators"]["quality_case_ids"]:
        differences = {}
        for round_id in rounds:
            hypogen = quality[case_id, round_id, "hypogen"]
            direct = quality[case_id, round_id, "direct_astra"]
            differences[round_id] = hypogen - direct if None not in (hypogen, direct) else None
        values = differences.values()
        dispersion[case_id] = {"paired_differences": differences,
                               "span": None if None in values else max(values) - min(values)}

    depth = {}
    for row in measured["aggregates"]:
        if row["arm"] == "direct_astra":
            baseline = row["primary_mean_depth"]
            headroom = None if baseline is None else 8 - baseline
            depth[row["round"]] = {"headroom": headroom,
                                   "margin_to_threshold": None if headroom is None else headroom - 0.5}
    return {"final_target_status": exclusion, "quality_reviewer_dispersion": dispersion,
            "depth_headroom": depth}
