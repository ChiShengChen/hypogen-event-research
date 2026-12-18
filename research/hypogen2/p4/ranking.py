"""Post hoc fixed-pool ceiling and V20 one-slot diagnostic, separate from the P4 trial."""

import json
from collections import Counter

from research_app import mechanism_discovery
from research_app.economic_selection import allocate

from .design import ARMS, HERE, WRITERS, packets, read, require
from .score import evaluate


def project(proposal, event, *, include_clue):
    """Map only the written checks to V20 leads. No inferred priors, external evidence or gold targets."""
    metric = proposal["metric"]
    question = metric
    if include_clue:
        report = {
            "target": event["issuer"],
            "event_text": event["event"],
            "horizon": event["period"],
        }
        question = mechanism_discovery.build(report, {"proposal": proposal, "gap": ""})[
            "question"
        ]
    lead = {
        "question": question,
        "metric": metric,
        "mechanism": " ".join(proposal[k + "_mechanism"] for k in ("upper", "lower")),
        "profit_flip": " ".join(proposal[k + "_reason"] for k in ("upper", "lower")),
        "scope": event["issuer"],
        "period": event["period"],
        "source": proposal["source"],
        "evidence_ids": [],
    }
    return {"question": question, "lead": lead}


def rank(events, answers, aliases, *, include_clue=False):
    """This stage can run using just the two anonymous main checks and event metadata."""
    pool = {r["id"]: {} for r in events}
    context = {r["id"]: r for r in events}
    for writer, (arm, _) in WRITERS.items():
        for row in answers[writer]:
            sid = aliases[row["id"]]
            require(
                arm not in pool[sid] and row["proposal"],
                "expected one nonempty choice per arm",
            )
            pool[sid][arm] = project(
                row["proposal"], context[sid], include_clue=include_clue
            )
    ranked = {}
    for sid, proposals in pool.items():
        require(set(proposals) == set(ARMS), "missing proposals")
        lookup = {p["question"]: a for a, p in proposals.items()}
        require(len(lookup) == 2, "need distinct written candidates")
        _, audit = allocate([], list(proposals.values()), [], 1, {"evidence": []}, [])
        profiles = {
            lookup[item["question"]]: {
                k: item[k] for k in ("base", "features", "lever")
            }
            for item in audit["ranking"]
        }
        chosen = [
            lookup[item["question"]] for item in audit["ranking"] if item["chosen"]
        ]
        require(len(chosen) <= 1 and audit["eligible"] == 2, "one slot for two leads")
        ranked[sid] = {
            "scores": profiles,
            "choice": chosen[0] if chosen else None,
            "ties": audit["tied_sets"],
        }
    return ranked


def analyze(*, include_clue=False):
    ranked = rank(
        read(HERE / "events.json"),
        read(HERE / "answers.json"),
        packets()[0],
        include_clue=include_clue,
    )
    # Only after every choice is made do we join the vote-based labels.
    study = evaluate(read(HERE / "ratings.json"))
    totals = Counter()
    for sid, row in ranked.items():
        arms = study["cases"][sid]
        require(
            not any(r["rejection"] for r in arms.values()),
            "pool includes invalid proposals",
        )
        passing = [arm for arm in ARMS if arms[arm]["pass"]]
        row["passing"] = passing
        row["covered"] = bool(passing)
        row["hit"] = row["choice"] in passing
        totals[
            "both"
            if len(passing) == 2
            else "neither"
            if not passing
            else passing[0] + "_only"
        ] += 1
    covered = [k for k, r in ranked.items() if r["covered"]]
    missed = [k for k, r in ranked.items() if r["covered"] and not r["hit"]]
    pairs = sorted({sid[:-1] for sid in ranked})
    summary = {
        "n": len(ranked),
        "both": totals["both"],
        "direct_only": totals["direct_only"],
        "switch_only": totals["switch_only"],
        "neither": totals["neither"],
        "oracle": len(covered),
        "v20": len(covered) - len(missed),
        "v20_tied": sum(r["ties"] > 1 for r in ranked.values()),
        "v20_abstain": sum(r["choice"] is None for r in ranked.values()),
        "v20_selection_misses": missed,
        "oracle_pairs": sum(all(ranked[k + s]["covered"] for s in "ab") for k in pairs),
        "v20_pairs": sum(all(ranked[k + s]["hit"] for s in "ab") for k in pairs),
        "expected_uniform": sum(len(r["passing"]) / 2 for r in ranked.values()),
    }
    return {"summary": summary, "rows": ranked}


if __name__ == "__main__":
    for include_clue, name in (
        (False, "ranking.json"),
        (True, "ranking_question.json"),
    ):
        output = analyze(include_clue=include_clue)
        require(output == read(HERE / name), "frozen ranking replay changed")
        print(name, json.dumps(output["summary"], indent=2))
