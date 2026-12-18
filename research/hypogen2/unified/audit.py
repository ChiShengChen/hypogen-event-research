"""Deterministically reconstruct product pools, selection ballots and independent grade sheets."""

from collections import Counter
from pathlib import Path

from research.hypogen2.p4.design import (
    RUBRIC,
    compact,
    digest,
    read,
    require,
    shuffle,
    tokens,
    write,
)
from research_app import contrast
from research_app import unified_pool as pool

from .study import HERE, LIMITS, WRITERS, manifest, packets

JUDGES = ("u", "v")
SELECTORS = ("r1", "r2")


def rows(path, ids, fields):
    answers = read(path)
    require(
        [a["id"] for a in answers] == list(ids)
        and all(set(a) == {"id", *fields} for a in answers),
        str(path),
    )
    return answers


def generation():
    key = read(HERE / "key.json")
    require(
        compact(manifest(key)) == compact(read(HERE / "design_lock.json")),
        "design changed",
    )
    events = {x["id"]: x for x in read(HERE / "events.json")}
    refs = {x["id"]: x for x in key}
    aliases, bundles = packets()
    index = {v: k for k, v in aliases.items()}
    count = tokens()
    answers = {k: {} for k in events}
    lengths = {}
    for name, (route, _) in WRITERS.items():
        data = rows(
            HERE / (name + ".json"),
            [r["id"] for r in bundles[name]],
            ["proposal", "gap"],
        )
        lengths[name] = [count(compact(row)) for row in data]
        require(max(lengths[name]) <= LIMITS["output"], "generation length")
        for row in data:
            k = index[row.pop("id")]
            answers[k][route] = row
    trials = {}
    review = {}
    for k, event in events.items():
        report = {
            "event_text": event["event"],
            "target": event["issuer"],
            "horizon": event["period"],
        }
        cards, attempts = pool.collect(report, answers[k].items())
        form, mapping = pool.ballot(report, cards)
        trials[k] = {
            "answers": answers[k],
            "cards": cards,
            "attempts": attempts,
            "form": form,
            "mapping": mapping,
            "report": report,
        }
        for arm, response in answers[k].items():
            p = response["proposal"]
            view = (
                {field: p.get(field) for field in ("clue", *contrast.Pair.model_fields)}
                if isinstance(p, dict)
                else None
            )
            review[k, arm] = {**event, **refs[k], "proposal": view}
    packets_by_name = {}
    order = {}
    for judge in JUDGES:
        order[judge] = shuffle(list(review), "ue-review-" + judge)
        packets_by_name[judge] = [
            dict(review[idx], id=f"R{i:02}") for i, idx in enumerate(order[judge], 1)
        ]
    inputs = {}
    for name in SELECTORS:
        pack = []
        for case in bundles["w" + name[1]]:
            trial = trials[index[case["id"]]]
            if len(trial["cards"]) >= 2:
                pack.append({"id": case["id"], **trial["form"]})
        sizes = [count(pool.COMPARE + "\n" + compact(x)) for x in pack]
        require(max(sizes, default=0) <= LIMITS["choose_input"], "ballot too long")
        inputs[name] = sizes
        packets_by_name[name] = pack
    lock = {
        "generation": digest(answers),
        "packets": {name: digest(pack) for name, pack in packets_by_name.items()},
        "outputs": lengths,
        "selector_inputs": inputs,
        "statuses": dict(
            Counter(row["status"] for t in trials.values() for row in t["attempts"])
        ),
    }
    return lock, packets_by_name, trials, order


def prepare(dest):
    lock, sheets, _, _ = generation()
    write(HERE / "review_lock.json", lock)
    for name, sheet in sheets.items():
        prompt = RUBRIC if name in JUDGES else pool.COMPARE
        (Path(dest) / (name + ".txt")).write_text(
            prompt + "\n" + "\n".join(map(compact, sheet)) + "\n"
        )
    print(lock["statuses"], {n: len(s) for n, s in sheets.items()})
