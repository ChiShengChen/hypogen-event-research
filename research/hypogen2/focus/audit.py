"""Replay both first-pass routes and strip private fields before independent review."""

from pathlib import Path

from research.hypogen2.adaptive.audit import read_answers
from research.hypogen2.p4.design import (
    compact,
    digest,
    read,
    require,
    shuffle,
    tokens,
    write,
)
from research_app import adaptive_selection as adaptive
from research_app import contrast, economic_focus, unified_pool
from research_app.enrichment import archived_literal_counts

from .design import HERE, LIMITS, PROMPTS, RUBRIC, WRITERS, emit, manifest, packets


@archived_literal_counts()
def replay(event, arm, raw, *, calendar=False):
    report = {
        "target": event["issuer"],
        "horizon": event["period"],
        "event_text": event["event"],
    }
    seen = []

    class Recorded:
        def _generate(self, schema, prompt, data):
            seen.append((prompt, data))
            return schema.model_validate(raw)

    if arm == "direct":
        before = raw
        result = adaptive.generate(report, Recorded(), adaptive.Generate(max_calls=1))
        audits = result["adaptive"]["audits"]
        edits = audits[0]["edits"] if audits else []
    else:
        require(arm == "focus", "unknown route")
        try:
            before = economic_focus.compile_answer(report, raw)
        except (ValueError, TypeError):
            before = None
        result = economic_focus.generate(
            report, Recorded(), economic_focus.Generate(), calendar=calendar
        )
        edits = result["focus"]["edits"]
    require(seen == [(PROMPTS[arm], event)] and result["calls"] == 1, "input mismatch")
    accepted = result["ready"]
    require(len(result["candidates"]) == int(accepted), "candidate count")
    require(result["suggestion"]["id"] == ("C1" if accepted else None), "selection")
    status = {
        "raw_valid": bool(unified_pool.collect(report, [(arm, before)])[0]),
        "valid": accepted,
        "edits": edits,
        "failure": None if accepted else result["attempts"][0]["reason"],
    }
    if not accepted:
        return status, None
    plan = result["candidates"][0]["plan"]
    return status, {
        "clue": plan["discovery"]["clue"],
        **{k: plan[k] for k in contrast.Pair.model_fields},
    }


def mask(review):
    sheets, order = {}, {}
    for panel in ("u", "v"):
        groups = [[] for _ in range(3)]
        for j, event_id in enumerate(
            shuffle(sorted({k for k, _ in review}), "ef-events-" + panel)
        ):
            pair = [(event_id, a) for a in PROMPTS if (event_id, a) in review]
            available = [(j + i) % 3 for i in range(3)]
            for idx in shuffle(pair, "ef-order-" + panel):
                group = min(available, key=lambda i: len(groups[i]))
                available.remove(group)
                groups[group].append(idx)
        for i, group in enumerate(groups, 1):
            name = f"{panel}{i}"
            order[name] = shuffle(group, "ef-sheet-" + name)
            require(len({k for k, _ in group}) == len(group), "duplicated event")
            sheets[name] = [
                dict(review[idx], id=f"R{n:03}") for n, idx in enumerate(order[name], 1)
            ]
        require(sorted(idx for g in groups for idx in g) == sorted(review), "coverage")
    return sheets, order


def stage():
    key = read(HERE / "key.json")
    config = read(HERE / "lock.json")
    require(compact(manifest(key)) == compact(config), "changed design")
    refs = {r["id"]: r for r in key}
    index, packets_by_name = packets()
    count = tokens()
    review, answers = {}, {}
    cases = {k: {} for k in sorted(refs)}
    for name, sheet in packets_by_name.items():
        arm = WRITERS[name][0]
        rows = read_answers(HERE / f"{name}.json", sheet, ("proposal", "gap"))
        answers[name] = digest(rows)
        for n, (item, row) in enumerate(zip(sheet, rows, strict=True)):
            k = index[item["id"]]
            event = {x: item[x] for x in ("issuer", "period", "event")}
            size = count(compact(row))
            raw = (
                {x: row[x] for x in ("proposal", "gap")}
                if size <= LIMITS["output"]
                else None
            )
            status, proposal = replay(event, arm, raw)
            if raw is None:
                status["failure"] = "output limit"
            require(arm not in cases[k], "duplicate response")
            cases[k][arm] = {
                **status,
                "writer": name,
                "alias": item["id"],
                "input": config["inputs"][name][n],
                "output": size,
            }
            if proposal:
                review[k, arm] = {**event, **refs[k], "proposal": proposal}
    require(all(set(t) == set(PROMPTS) for t in cases.values()), "missing response")
    sheets, order = mask(review)
    record = {
        "answers": answers,
        "cases": digest(cases),
        "order": digest(order),
        "sheets": {k: digest(v) for k, v in sheets.items()},
    }
    return record, sheets, order, cases


def prepare(dest):
    record, sheets, _, _ = stage()
    write(HERE / "review_lock.json", record)
    Path(dest).mkdir(parents=True, exist_ok=True)
    for name, sheet in sheets.items():
        emit(dest, name, RUBRIC, sheet)
        print(name, len(sheet))
