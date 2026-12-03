"""Paired development status diagnostic; not a semantic or promotion gate."""
from collections import Counter

STATUSES = {"supported", "ruled_out", "unresolved"}


def paired_status_gate(reference, old, new):
    """All maps use frozen (case_id, target_id) keys; predictions are final statuses.

    The caller must bind these to a sealed manifest and native replays. Missing,
    extra, or invalid predictions make the comparison unevaluable. The returned
    per-target rows are private; aggregate counts can be published.
    """
    if not reference or any(v not in STATUSES for v in reference.values()):
        raise ValueError("invalid frozen reference")
    if any(set(arm) != set(reference) or any(v not in STATUSES for v in arm.values())
           for arm in (old, new)):
        return {"status": "incomplete", "passed": False, "summary": None, "rows": None}
    rows = [{"case_id": k[0], "target_id": k[1], "reference": y,
             "old": old[k], "new": new[k]} for k, y in sorted(reference.items())]
    summary = {}
    for label, y in (("false_exclusion", "unresolved"), ("exclusion_recall", "ruled_out")):
        transitions = Counter((r["old"] == "ruled_out", r["new"] == "ruled_out")
                              for r in rows if r["reference"] == y)
        n = sum(transitions.values())
        a = transitions[True, False] + transitions[True, True]
        b = transitions[False, True] + transitions[True, True]
        summary[label] = {"denominator": n, "old_numerator": a, "new_numerator": b,
                          "old_rate": a / n if n else None, "new_rate": b / n if n else None,
                          "delta": (b - a) / n if n else None,
                          "removed_ruled_out": transitions[True, False],
                          "added_ruled_out": transitions[False, True]}
    summary["reference_status_corrected"] = sum(r["old"] != r["reference"] == r["new"] for r in rows)
    summary["reference_status_regressed"] = sum(r["old"] == r["reference"] != r["new"] for r in rows)
    f, r = summary["false_exclusion"], summary["exclusion_recall"]
    if not f["denominator"] or not r["denominator"]:
        status = "not_evaluable"
    elif f["old_numerator"] == f["new_numerator"] == 0:
        status = "indistinguishable"
    elif f["new_numerator"] < f["old_numerator"] and r["new_numerator"] >= r["old_numerator"]:
        status = "status_gate_passed"
    else:
        status = "status_gate_failed"
    return {"status": status, "passed": status == "status_gate_passed", "summary": summary, "rows": rows}
