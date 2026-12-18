"""Build the two sequential locks. Only stage() can read the answer key."""

from functools import cache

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

from .design import (
    ARMS,
    FIRST,
    HERE,
    IDS,
    LIMITS,
    PROMPTS,
    RUBRIC,
    emit,
    inputs,
    manifest,
    packets,
    references,
)
from .routes import production, run

COUNT = cache(tokens)


def unpack(name, items, arm):
    count = COUNT()
    answers = read_answers(HERE / f"{name}.json", items, ("proposal", "gap"))
    for event, row in zip(items, answers, strict=True):
        size = count(compact(row))
        raw = (
            {key: row[key] for key in ("proposal", "gap")}
            if size <= LIMITS["output"]
            else None
        )
        visible = {x: event[x] for x in ("issuer", "period", "event")}
        record = run(visible, arm, raw)
        if raw is None:
            record["failure"] = "output limit"
        record.update(
            sheet=name,
            alias=row["id"],
            input=inputs(event, count),
            output=size,
            answer=digest(row),
        )
        yield visible, raw, record


def split(ids):
    groups = [[] for _ in range(3)]
    for company in shuffle(sorted({k[:2] for k in ids}), "rtr-companies"):
        available = list(range(3))
        for k in shuffle([k for k in ids if k[:2] == company], "rtr-order"):
            group = min(available, key=lambda i: len(groups[i]))
            groups[group].append(k)
            available.remove(group)
    require(
        sorted(k for group in groups for k in group) == sorted(ids), "missing retry"
    )
    return [shuffle(g, "rtr-retry") for g in groups if g]


def initial():
    lock = read(HERE / "lock.json")
    require(lock == manifest(lock["references"]), "design changed")
    index, sheets = packets()
    cases = {}
    for name, items in sheets.items():
        for event, raw, record in unpack(name, items, FIRST):
            k = index[record["alias"]]
            require(
                k not in cases and record["input"] == lock["inputs"][k], "first pass"
            )
            cases[k] = {"event": event, "raw": {FIRST: raw}, "rows": {FIRST: record}}
    require(sorted(cases) == IDS, "missing first draft")
    send = [k for k in IDS if cases[k]["rows"][FIRST]["initial"] == "invalid"]
    aliases = {k: f"B{i:03}" for i, k in enumerate(shuffle(send, "rtr-alias"), 1)}
    groups = split(send)
    retries = {}
    for i, group in enumerate(groups, 1):
        for arm in PROMPTS:
            retries[arm[0] + str(i)] = (
                arm,
                [{"id": aliases[k], **cases[k]["event"]} for k in group],
            )
    record = {
        "drafts": digest(cases),
        "sheets": digest(retries),
        "groups": groups,
        "symmetric_retry": [
            k for k in send if cases[k]["rows"][FIRST]["status"] == "invalid"
        ],
    }
    return record, retries, {v: k for k, v in aliases.items()}, cases


def prepare_retries(dest):
    record, sheets, _, _ = initial()
    write(HERE / "retry_lock.json", record)
    for name, (arm, rows) in sheets.items():
        emit(dest, name, PROMPTS[arm], rows)
        print(name, len(rows))
    print("Shared validation retries", len(record["symmetric_retry"]))


def distribute(review):
    sheets, order = {}, {}
    for panel in ("u", "v"):
        groups = [[], [], []]
        for j, k in enumerate(shuffle(sorted({k for k, a in review}), "rtr-" + panel)):
            free = [(j + i) % 3 for i in range(3)]
            pairs = [(k, a) for a in ARMS if (k, a) in review]
            for pair in shuffle(pairs, "rtr-vote-" + panel):
                i = min(free, key=lambda i: len(groups[i]))
                groups[i].append(pair)
                free.remove(i)
        for j, group in enumerate(groups, 1):
            require(len(group) == len({k for k, _ in group}), "repeated event")
            name = f"{panel}{j}"
            order[name] = shuffle(group, "rtr-panel-" + name)
            sheets[name] = [
                dict(review[pair], id=f"R{n:03}")
                for n, pair in enumerate(order[name], 1)
            ]
        require(
            sorted(k for group in groups for k in group) == sorted(review),
            "missing proposal",
        )
    return sheets, order


def stage():
    record, retries, index, cases = initial()
    require(record == read(HERE / "retry_lock.json"), "retry packet drift")
    for name, (arm, items) in retries.items():
        for event, raw, row in unpack(name, items, arm):
            case = cases[index[row["alias"]]]
            require(
                arm not in case["rows"] and case["event"] == event, "retry mismatch"
            )
            case["raw"][arm] = raw
            case["rows"][arm] = row
    for case in cases.values():
        rows = case["rows"]
        retried = rows[FIRST]["initial"] == "invalid"
        require(set(rows) == (set(ARMS) if retried else {FIRST}), "unpaired retry")
        if retried:
            require(rows["direct"]["input"] == rows["focus"]["input"], "input budget")
        production(case["event"], case["raw"], rows)
    key = read(HERE / "key.json")
    require(
        references(key) == read(HERE / "lock.json")["references"], "changed references"
    )
    review = {}
    for ref in key:
        k = ref["id"]
        for arm, row in cases[k]["rows"].items():
            if row["view"]:
                review[k, arm] = {**cases[k]["event"], **ref, "proposal": row["view"]}
    sheets, order = distribute(review)
    lock = {
        "cases": digest(cases),
        "order": digest(order),
        "sheets": {k: digest(v) for k, v in sheets.items()},
    }
    return lock, sheets, order, cases


def prepare_review(dest):
    lock, sheets, _, _ = stage()
    write(HERE / "review_lock.json", lock)
    for name, rows in sheets.items():
        emit(dest, name, RUBRIC, rows)
        print(name, len(rows))
