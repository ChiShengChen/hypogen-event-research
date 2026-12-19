"""Reproduce exploratory quarter recovery and test the optional direct-first route."""

import json
from collections import Counter
from copy import deepcopy

from research.hypogen2.p4.design import read, require, write
from research_app import contrast, economic_focus
from research_app.enrichment import archived_literal_counts

from .audit import replay, stage
from .design import HERE, WRITERS, packets
from .diagnostic import extra
from .score import evaluate, load_votes, summarize


def project(result):
    if not result["ready"]:
        return None
    plan = result["candidates"][0]["plan"]
    return {
        "clue": plan["discovery"]["clue"],
        **{k: plan[k] for k in contrast.Pair.model_fields},
    }


def primary_and_supplement():
    primary = evaluate()
    require(read(HERE / "results.json") == primary, "primary")
    key, sheets, order = extra()
    require(key == read(HERE / "quarter_lock.json"), "quarter lock")
    votes, hashes = load_votes(sheets, order)
    _, original, first, _ = stage()
    projected = {}
    for ballots, assignment in ((original, first), (sheets, order)):
        for name, items in ballots.items():
            if name.startswith("u"):
                for idx, item in zip(assignment[name], items, strict=True):
                    require(idx not in projected, "duplicate review")
                    projected[idx] = item["proposal"]
    cases = deepcopy(primary["cases"])
    supplemental = []
    for record in key["recovered"]:
        k, a = record["id"], record["arm"]
        r = cases[k][a]
        require(not r["valid"] and a == "focus", "unexpected route")
        r.update(valid=True, failure=None, votes=votes[k, a])
        for f in ("fit", "test"):
            r[f] = all(v[f] for v in r["votes"].values())
        r["hit"] = r["fit"] and r["test"]
        supplemental.append(
            {
                **record,
                "proposal": projected[k, a],
                "votes": r["votes"],
                "hit": r["hit"],
            }
        )
    require(len(supplemental) == len(votes), "supplement size")
    return cases, projected, supplemental, hashes


def routes():
    index, sheets = packets()
    events, answers = {}, {}
    for name, sheet in sheets.items():
        arm = WRITERS[name][0]
        for item, row in zip(sheet, read(HERE / f"{name}.json"), strict=True):
            k = index[item["id"]]
            events[k] = {f: item[f] for f in ("issuer", "event", "period")}
            answers[k, arm] = {f: row[f] for f in ("proposal", "gap")}
    return events, answers


@archived_literal_counts()
def check_route(event, raw, views):
    report = {
        "target": event["issuer"],
        "horizon": event["period"],
        "event_text": event["event"],
    }
    requested = []

    class Recorded:
        def _generate(self, schema, prompt, data):
            require(data == event, "unexpected context")
            arm = "focus" if schema is economic_focus.Answer else "direct"
            requested.append(arm)
            return schema.model_validate(raw[arm])

    pool = economic_focus.generate(
        report, Recorded(), economic_focus.Generate(direct_first=True)
    )
    require(
        len(requested) == pool["calls"] and requested[0] == "direct", "direct first"
    )
    require(
        (len(requested) == 2) == (pool["attempts"][0]["status"] == "invalid"),
        "retry policy",
    )
    require(
        len(requested) <= 2 and (len(requested) == 1 or requested[-1] == "focus"),
        "call limit",
    )
    require(project(pool) == views[requested[-1]], "wrong proposal")
    return requested


def compare():
    cases, projections, supplemental, hashes = primary_and_supplement()
    calendar = summarize(cases)
    events, answers = routes()
    logs = {}
    for k, row in cases.items():
        raw = {a: answers[k, a] for a in row}
        views = {a: projections.get((k, a)) for a in row}
        for a in row:
            status, view = replay(events[k], a, raw[a], calendar=True)
            require(
                views[a] == view and status["valid"] == row[a]["valid"], "product drift"
            )
        calls = check_route(events[k], raw, views)
        final = dict(row[calls[-1]])
        for field in ("input", "output"):
            final[field] = sum(row[a][field] for a in calls)
        logs[k] = {
            "calls": calls,
            "valid": final["valid"],
            "hit": final["hit"],
            "input": final["input"],
            "output": final["output"],
        }
        row["focus"] = final
    hybrid = summarize(cases)
    require(not hybrid["comparison"]["lost"], "replaced direct")
    # Retaining all valid primary answers makes signed swaps uninformative for fallback.
    fallback = {
        k: hybrid["arms"]["focus"][k]
        for k in (
            "valid",
            "fit",
            "test",
            "hit",
            "complete_pairs",
            "input",
            "output",
            "visible",
            "by_source",
        )
    }
    fallback.update(
        visible_ratio=hybrid["comparison"]["visible_ratio"],
        gained=hybrid["comparison"]["gained"],
        calls=sum(len(log["calls"]) for log in logs.values()),
        pair_changes=dict(Counter(map(str, hybrid["comparison"]["pair_changes"]))),
        missed_union=sorted(
            set(calendar["comparison"]["gained"]) - set(hybrid["comparison"]["gained"])
        ),
    )
    return {
        "calendar": calendar,
        "direct_first": fallback,
        "ballots": hashes,
        "supplement": supplemental,
        "routes": logs,
    }


if __name__ == "__main__":
    result = compare()
    path = HERE / "exploratory.json"
    if path.exists():
        require(read(path) == result, "replay mismatch")
    else:
        write(path, result)
    print(json.dumps(result["direct_first"], ensure_ascii=False, indent=2))
