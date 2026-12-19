"""Post-hoc sensitivity only. Pause unusable formulas before asking about money."""

from collections import Counter

from research.hypogen2.compiler.replay import report
from research.hypogen2.p4.design import compact, read, require, write
from research.hypogen2.receipts.design import sheets, table
from research_app import receipt_preflight as check

from .score import ARCHIVES, ARMS, HERE, extra, live, outcome, restore, vectors


def run():
    cases = read(HERE / "cases.json")
    records, options, *_ = restore(
        cases, read(HERE / "answers.json"), read(HERE / "usage.json")
    )
    baseline = read(HERE / "results.json")
    output = {}
    for arm in ARMS:
        output[arm] = {}
        for archive in ARCHIVES:
            result = Counter()
            updates = {}
            for q, r in records.items():
                old = baseline["events"][q][arm]["scores"][archive]
                p = options[q][arm]
                if p is None:
                    result.update(old)
                    continue
                tx = {
                    f.symbol: next(
                        k
                        for k, (label, _unit) in r["fields"].items()
                        if f.label == label
                    )
                    for f in p.fields
                }
                check_input = check.Check(
                    proposal=p.model_dump(), batches=sheets(r, archive, tx)
                )
                diagnosis = check.inspect(report(r["view"]), check_input)
                if not diagnosis["proposal"]:
                    result.update(old)
                    continue
                # Only now expose the reference algorithms to the scorer. Use the
                # same chosen inputs throughout the entire two-step run.
                reduced = extra.Candidates(**diagnosis["proposal"])
                ref, _ = vectors(r, live.Proposal(**r["proposal"]))
                d = outcome(r, reduced, ref, {a: table(r, a) for a in ARCHIVES})
                updates[q] = {
                    "paused": diagnosis["invalid"],
                    "traces": d["traces"][archive],
                }
                result.update(d["scores"][archive])
            output[arm][archive] = {"changed": updates, "scores": dict(result)}
    return output


if __name__ == "__main__":
    data = run()
    path = HERE / "preflight.json"
    if path.exists():
        require(data == read(path), "sensitivity drift")
    else:
        write(path, data)
    print(
        compact({k: v["archive"] for k, v in data.items() if v["archive"]["changed"]})
    )
