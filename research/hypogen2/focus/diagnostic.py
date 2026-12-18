"""Exploratory only. Replay a conservative calendar rewrite on rejected first drafts."""

from collections import Counter

from research.hypogen2.p4.design import digest, read, require, shuffle, write
from research_app import adaptive_selection as adaptive
from research_app import contrast, economic_focus, unified_pool
from research_app.economic_quarters import rewrite

from .audit import stage
from .design import HERE, PROMPTS, RUBRIC, emit, packets


def recover():
    lock, _, _, cases = stage()
    require(lock == read(HERE / "review_lock.json"), "primary experiment")
    index, sheets = packets()
    rows = {}
    for name, sheet in sheets.items():
        for item, answer in zip(sheet, read(HERE / f"{name}.json"), strict=True):
            k = index[item["id"]]
            arm = next(a for a in PROMPTS if cases[k][a]["writer"] == name)
            if cases[k][arm]["valid"] or cases[k][arm]["failure"] == "output limit":
                continue
            context = {x: item[x] for x in ("event", "issuer", "period")}
            report = {
                "event_text": item["event"],
                "target": item["issuer"],
                "horizon": item["period"],
            }
            raw = {f: answer[f] for f in ("proposal", "gap")}
            if arm == "focus":
                try:
                    raw = economic_focus.compile_answer(report, raw)
                except ValueError:
                    continue
            prepared, _ = adaptive._prepare(report, raw)
            if not prepared or prepared["proposal"] is None:
                continue
            fields, edits = rewrite(context, prepared["proposal"])
            if not edits:
                continue
            cards, _ = unified_pool.collect(
                report, [(arm, {**prepared, "proposal": fields})]
            )
            if not cards:
                continue
            plan = cards[0]["plan"]
            proposal = {
                "clue": plan["discovery"]["clue"],
                **{f: plan[f] for f in contrast.Pair.model_fields},
            }
            rows[k, arm] = {"edits": edits, "view": {**context, "proposal": proposal}}
    return rows


def extra():
    # No use of labels until both proposals and the set to review are fixed.
    rows = recover()
    refs = {r["id"]: r for r in read(HERE / "key.json")}
    sheets, order = {}, {}
    for panel in ("u", "v"):
        groups = [[], []]
        for k in shuffle(sorted({k for k, _ in rows}), "extra-" + panel):
            matches = shuffle(
                [(k, a) for a in PROMPTS if (k, a) in rows], "quarter-" + panel
            )
            first = int(len(groups[1]) < len(groups[0]))
            for offset, pair in enumerate(matches):
                groups[(first + offset) % 2].append(pair)
        for i, group in enumerate(groups, 4):
            name = panel + str(i)
            order[name] = shuffle(group, "sheet-" + name)
            require(len({k for k, _ in group}) == len(group), "repeat")
            sheets[name] = [
                {**rows[idx]["view"], **refs[idx[0]], "id": f"R{n:03}"}
                for n, idx in enumerate(order[name], 1)
            ]
    record = {
        "order": digest(order),
        "sheets": {k: digest(v) for k, v in sheets.items()},
        "recovered": [
            {"id": k, "arm": arm, "edits": data["edits"]}
            for (k, arm), data in sorted(rows.items())
        ],
    }
    return record, sheets, order


def prepare(dest):
    record, sheets, _ = extra()
    print(Counter(r["arm"] for r in record["recovered"]))
    write(HERE / "quarter_lock.json", record)
    for name, sheet in sheets.items():
        emit(dest, name, RUBRIC, sheet)
        print(name, len(sheet))
