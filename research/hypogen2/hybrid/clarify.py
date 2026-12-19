"""Post-hoc only. Does a concrete clause question exist? No hypothetical answers."""

from collections import Counter
from pathlib import Path

from research.hypogen2.compiler.replay import report
from research.hypogen2.receipts.design import sheets
from research_app import receipt_clarification as ask

from .score import ARMS, HERE, read, require, restore, write


def run(folder: Path = HERE):
    stored = read(folder / "results.json")
    records, state, *_ = restore(
        *(read(folder / (name + ".json")) for name in ("cases", "answers", "usage"))
    )
    out = {}
    for arm in ARMS:
        counts = Counter()
        groups = {}
        for q, r in records.items():
            cell = stored["events"][q][arm]
            traces = cell["traces"]["archive"]
            tied = Counter(
                tuple(active)
                for status, _reads, active, _alerts in traces.values()
                if status == "unresolved"
            )
            if not tied:
                continue
            p = state["pools"][q][arm]
            tx = {
                f.symbol: next(
                    k for k, v in r["fields"].items() if v == [f.label, f.unit]
                )
                for f in p.fields
            }
            batches = sheets(r, fields=tx)
            rep = report(r["view"])
            for active, count in tied.items():
                counts["worlds"] += count
                counts["groups"] += 1
                follow = ask.question(rep, p, batches, active)
                if follow:
                    counts["questions"] += 1
                    counts["applicable_worlds"] += count
                    if follow["distinct"] == len(active):
                        counts["all_distinct"] += 1
                        counts["distinct_worlds"] += count
                groups.setdefault(q, []).append(
                    {"active": list(active), "worlds": count, "example": follow}
                )
        out[arm] = {"summary": dict(counts), "events": groups}
    return out


if __name__ == "__main__":
    result = run()
    path = HERE / "clarify.json"
    if path.exists():
        require(read(path) == result, "change to exploratory analysis")
    else:
        write(path, result)
    for k, v in result.items():
        print(k, v["summary"])
