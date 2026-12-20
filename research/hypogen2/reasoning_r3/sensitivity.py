"""Exploratory diagnostics. No changes to the locked decisions or primary means."""

from statistics import mean, median

from .pipeline import HERE, require_same
from .sources import read


def tail(rows):
    observed = [r for r in rows if r["winners"]]
    report = {"n": len(observed), "methods": {}}
    if not observed:
        return report
    for name in observed[0]["metrics"]:
        errors = [r["metrics"][name]["loss"] for r in observed]
        hits = [r["metrics"][name]["hit"] / len(r["winners"]) for r in observed]
        report["methods"][name] = {
            "median": round(median(errors), 7),
            "maximum": round(max(errors), 7),
            "over_100": sum(v > 100 for v in errors),
            "fractional_wins": round(sum(hits), 7),
        }
    for other in ("hit", "robust", "recent", "growth", "carry"):
        deltas = [
            r["metrics"][other]["loss"] - r["metrics"]["error"]["loss"]
            for r in observed
        ]
        if len(deltas) > 1:
            report[other + "_minus_error"] = {
                "median_paired": round(median(deltas), 7),
                "leave_one_out_range": [
                    round((sum(deltas) - v) / (len(deltas) - 1), 7)
                    for v in (max(deltas), min(deltas))
                ],
            }
    return report


def analyze(details):
    result = {q: tail(rows) for q, rows in details.items()}
    # Follow the issuer contributing the single largest Q3 robust-to-error reduction.
    seen = [r for r in details["q3"] if r["winners"]]
    if seen:
        extreme = max(
            seen,
            key=lambda r: (
                r["metrics"]["robust"]["loss"] - r["metrics"]["error"]["loss"]
            ),
        )
        result["excluding_largest_q3_gain"] = {}
        for q, rows in details.items():
            remaining = [r for r in rows if r["winners"] and r["cik"] != extreme["cik"]]
            if remaining:
                result["excluding_largest_q3_gain"][q] = {
                    "n": len(remaining),
                    "means": {
                        n: round(mean(r["metrics"][n]["loss"] for r in remaining), 7)
                        for n in ("hit", "error", "robust", "carry", "recent")
                    },
                }
    return result


if __name__ == "__main__":
    import sys
    from pathlib import Path

    from .pipeline import run

    root = Path(sys.argv[1])
    run(root, "verify")
    require_same(analyze(read(root / "details.json")), HERE / "sensitivity.json")
    print("Sensitivity checks reproduced")
