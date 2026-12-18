"""The previous sixteen disclosed examples are development cases, not new evidence."""

import json
from pathlib import Path

from research.hypogen2.p4.design import read, require
from research.hypogen2.unified.study import HERE as PREVIOUS
from research.hypogen2.unified.study import packets
from research_app import adaptive_selection as policy
from research_app import unified_pool

ARCHIVE = Path(__file__).with_name("regression.json")


def audit():
    aliases, _ = packets()
    cases = {k: v for k, v in read(PREVIOUS / "results.json")["cases"].items()}
    examples = {e["id"]: e for e in read(PREVIOUS / "events.json")}
    rows = {}
    for name in ["w3", "w4"]:
        for answer in read(PREVIOUS / f"{name}.json"):
            alias = answer.pop("id")
            k = next(k for k, v in aliases.items() if v == alias)
            e = examples[k]
            report = {
                "event_text": e["event"],
                "target": e["issuer"],
                "horizon": e["period"],
            }
            checked, edits = policy._prepare(report, answer)
            old = bool(unified_pool.collect(report, [("direct", answer)])[0])
            new = bool(unified_pool.collect(report, [("direct", checked)])[0])
            vote = "direct" in cases[k]["raw"]
            require((old and vote) == cases[k]["success"]["direct"], "archive mismatch")
            rows[k] = {
                "direct": old and vote,
                "normalized": new and vote,
                "edits": edits,
            }
    require(len(rows) == 16, "development cases")
    summary = {}
    for method in ["direct", "normalized"]:
        hits = [k for k, v in rows.items() if v[method]]
        summary[method] = {
            "hits": len(hits),
            "pairs": sum(
                f"{p:02}a" in hits and f"{p:02}b" in hits for p in range(1, 9)
            ),
        }
    return {"summary": summary, "cases": dict(sorted(rows.items()))}


if __name__ == "__main__":
    results = audit()
    require(results == read(ARCHIVE), "regression archive changed")
    print(json.dumps(results["summary"]))
