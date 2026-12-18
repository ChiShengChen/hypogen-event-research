"""Rebuild masked follow-ups and ballots. Generation and scoring share the product code."""

from collections import Counter
from functools import cache

from research.hypogen2.p4.design import (
    compact,
    digest,
    read,
    require,
    shuffle,
    tokens,
    write,
)
from research_app import adaptive_selection as policy
from research_app import contrast, unified_pool

from .design import DIRECT, HERE, LIMITS, RUBRIC, emit, manifest, packets

COUNT = cache(tokens)


def read_answers(path, sheet, fields):
    data = read(path)
    require([row["id"] for row in data] == [row["id"] for row in sheet], str(path))
    require(all(set(row) == {"id", *fields} for row in data), "fields")
    return data


def writer(name, sheet):
    count = COUNT()
    for row in read_answers(HERE / f"{name}.json", sheet, ("proposal", "gap")):
        size = count(compact(row))
        alias = row.pop("id")
        yield alias, row if size <= LIMITS["output"] else None, size


def replay(case, second=None):
    seen = []

    class Recorded:
        def _generate(self, schema, prompt, data):
            require(schema is policy.discovery.Answer, "schema")
            seen.append((prompt, data))
            if len(seen) == 1:
                require(prompt == DIRECT and data == case["public"], "direct")
                return case["direct"]
            require(len(seen) == 2 and prompt == policy.FOLLOW, "escalation")
            return second

    result = policy.generate(case["report"], Recorded(), policy.Generate())
    require(len(seen) == result["calls"], "calls")
    return result, seen[1][1] if len(seen) == 2 else None


def stage_one():
    index, sheets = packets()
    count = COUNT()
    events = {r["id"]: r for r in read(HERE / "events.json")}
    config = read(HERE / "design_lock.json")
    require(
        config["sheets"] == digest(sheets) and config["direct"] == digest(DIRECT),
        "draft packet changed",
    )
    cases = {}
    groups = {"x1": [], "x2": []}
    for name, sheet in sheets.items():
        for n, (alias, answer, size) in enumerate(writer(name, sheet)):
            k = index[alias]
            row = events[k]
            public = {f: row[f] for f in ("issuer", "period", "event")}
            report = {
                "target": row["issuer"],
                "horizon": row["period"],
                "event_text": row["event"],
            }
            case = {
                "report": report,
                "public": public,
                "direct": answer,
                "direct_in": config["inputs"][name][n],
                "direct_out": size,
            }
            cases[k] = case
            _, follow = replay(case)
            if follow:
                packet = {"id": alias, **follow}
                size = count(policy.FOLLOW + "\n" + compact(packet))
                require(size <= LIMITS["follow"], "follow cap")
                case["follow_in"] = size
                groups["x1" if int(name[1]) <= 3 else "x2"].append(packet)
    require(len(cases) == 100, "case count")
    sheets = {
        k + suffix: shuffle(group, "ad-follow")[i::2]
        for k, group in groups.items()
        for i, suffix in enumerate("ab")
        if len(group) > i
    }
    lock = {
        "cases": digest(cases),
        "prompt": digest(policy.FOLLOW),
        "settings": policy.Generate().model_dump(),
        "sheets": {name: digest(sheet) for name, sheet in sheets.items()},
    }
    return lock, sheets, cases


def prepare_second(dest):
    lock, sheets, _ = stage_one()
    write(HERE / "follow_lock.json", lock)
    for name, sheet in sheets.items():
        emit(dest, name, policy.FOLLOW, sheet)
        print(name, len(sheet))


def stage_two():
    key = read(HERE / "key.json")
    require(
        compact(manifest(key)) == compact(read(HERE / "design_lock.json")),
        "design mismatch",
    )
    refs = {r["id"]: r for r in key}
    lock, sheets, cases = stage_one()
    require(lock == read(HERE / "follow_lock.json"), "changed first pass")
    index, _ = packets()
    for name, sheet in sheets.items():
        for alias, answer, size in writer(name, sheet):
            cases[index[alias]].update(follow=answer, follow_out=size)
    review = {}
    for k, case in cases.items():
        result, packet = replay(case, case.get("follow"))
        require(bool(packet) == ("follow" in case), "route mismatch")
        a = bool(unified_pool.collect(case["report"], [("direct", case["direct"])])[0])
        routes = {c["id"]: c["route"] for c in result["candidates"]}
        kept = list(routes.values())
        case["methods"] = {
            "direct": "direct" if a else None,
            "normalized": "direct" if "direct" in kept else None,
            "adaptive": routes.get(result["suggestion"]["id"]),
        }
        case["kept"] = kept
        case["log"] = result["adaptive"]
        for arm in dict.fromkeys(kept + (["direct"] if a else [])):
            raw = case["direct" if arm == "direct" else "follow"]["proposal"]
            projection = {f: raw[f] for f in ("clue", *contrast.Pair.model_fields)}
            review[k, arm] = {**case["public"], **refs[k], "proposal": projection}
    judges, order = {}, {}
    for panel in ("u", "v"):
        groups = [[] for _ in range(3)]
        for idx in shuffle(list(review), "ad-eval-" + panel):
            eligible = [
                i
                for i, g in enumerate(groups)
                if not any(pair[0] == idx[0] for pair in g)
            ]
            group = min(eligible, key=lambda i: len(groups[i]))
            groups[group].append(idx)
        for i, g in enumerate(groups, 1):
            name = f"{panel}{i}"
            order[name] = g
            judges[name] = [
                dict(review[idx], id=f"R{n:03}") for n, idx in enumerate(g, 1)
            ]
    record = {
        "cases": digest(cases),
        "order": digest(order),
        "sheets": {n: digest(sheet) for n, sheet in judges.items()},
    }
    return record, judges, order, cases


def prepare_review(dest):
    record, judges, _, cases = stage_two()
    write(HERE / "review_lock.json", record)
    for name, sheet in judges.items():
        emit(dest, name, RUBRIC, sheet)
        print(name, len(sheet))
    print(Counter(case["log"]["action"] for case in cases.values()))
