"""Issue fresh blind packets in sequence. Rebuild and verify each predecessor first."""

from hashlib import sha256
from pathlib import Path
from random import Random

from research.hypogen2.compiler.replay import report
from research.hypogen2.discovery import design as prior
from research.hypogen2.discovery import score as engine
from research.hypogen2.p4.design import digest, read, require, tokens, write
from research.hypogen2.receipts.compare import vectors
from research.hypogen2.receipts.design import (
    LEDGERS,
    live,
    part,
    permute,
    reference,
    summary,
)
from research_app import receipt_alternatives as extra
from research_app import receipt_hybrid as mix
from research_app.earnings import EarningsError

HERE = Path(__file__).resolve().parent
ARMS = ("draft", "stock", "first", "double", "hybrid")
PHASES = ("draft", "add", "finish", "review")
LIMITS = {"start": 900, "stock": 450, "first": 225, "double": 225, "hybrid": 225}


def build(cases):
    require(
        len(cases)
        == len({c["issuer"] for c in cases})
        == len({c["event"] for c in cases})
        == 24,
        "case count",
    )
    out = {}
    for n, c in enumerate(permute(cases, "paired-v1"), 1):
        q = f"H{n:02}"
        cols = c["fields"]
        require(
            list(cols) in (list("ABC"), list("ABCD")) and len(c["rules"]) == 4,
            "case schema",
        )
        p = reference(c, permute(c["rules"], [q, "reference"]))
        live.compile_rules(c["event"], p)
        rng = Random(37216 + n)
        archive = {
            t: [[rng.randrange(13) for _ in cols] for _ in range(rng.randint(1, 3))]
            for t in LEDGERS
        }
        out[q] = {
            "view": {
                "event": c["event"],
                "issuer": c["issuer"],
                "period": "公告所述結算期",
            },
            "fields": cols,
            "proposal": p.model_dump(),
            "archive": archive,
            "sparse": {t: rows[:1] for t, rows in archive.items()},
        }
    return out


def validate(records):
    for q, r in records.items():
        ref, _ = vectors(r, live.Proposal(**r["proposal"]))
        require(
            len(set(ref.values())) == 4
            and all(len(x) == 500 and min(x) >= 0 for x in ref.values()),
            q,
        )


def initial(cases):
    records = build(cases)
    validate(records)
    books = prior.first(records)
    modules = (prior, engine, mix, extra, live, live.math)
    paths = [Path(__file__), HERE / "PROTOCOL.md"] + [Path(m.__file__) for m in modules]
    sources = {
        str(p.relative_to(HERE.parents[2])): sha256(p.read_bytes()).hexdigest()
        for p in paths
    }
    seal = {
        "sources": sources,
        "cases": digest(cases),
        "records": digest(records),
        "books": summary(books),
    }
    return records, books, seal


def packet_set(records, candidates, roles):
    books = {}
    for role in roles:
        for side in (0, 1):
            items = {}
            for q in part(records, side):
                p = candidates.get(q)
                if p is None:
                    continue
                rep = report(records[q]["view"])
                if role == "stock":
                    items[q] = extra.packet(rep, p, challenge=True)
                else:
                    items[q] = mix.packet(rep, p, guided=role == "hybrid")["data"]
            prompt = (
                extra.CHALLENGE
                if role == "stock"
                else mix.GUIDED
                if role == "hybrid"
                else mix.FREE
            )
            books[role + str(side)] = {"instruction": prompt, "items": items}
    return books


def recorded(q, role, books, answers, usage):
    name = role + str((int(q[1:]) - 1) % 2)
    require(usage[name][q][1] <= LIMITS[role], "visible cap exceeded")
    return prior.Recorded(books[name], q, answers[name])


def additions(records, drafts, books, answers, usage):
    pools = {}
    log = {}
    for q, p in drafts.items():
        pools[q] = {"draft": p, "stock": p, "first": None}
        log[q] = {}
        if p is None:
            continue
        rep = report(records[q]["view"])
        for role in ("stock", "first"):
            try:
                adapter = recorded(q, role, books, answers, usage)
                if role == "stock":
                    result = extra.extend(rep, p, adapter)
                    pools[q][role] = extra.Candidates(**result.pop("proposal"))
                else:
                    pools[q][role], result = mix.step(rep, p, adapter, guided=False)
                log[q][role] = result
            except (EarningsError, ValueError) as exc:
                log[q][role] = {"skipped": [str(exc)]}
    return pools, log


def finish(records, pools, log, books, answers, usage):
    for q, arms in pools.items():
        p = arms["first"]
        if p is None:
            arms.update(first=arms["draft"], double=arms["draft"], hybrid=arms["draft"])
            continue
        rep = report(records[q]["view"])
        pairs = mix.contrasts(rep, p)
        for role in ("double", "hybrid"):
            try:
                adapter = recorded(q, role, books, answers, usage)
                candidate, result = mix.step(rep, p, adapter, guided=role == "hybrid")
                arms[role] = candidate
                # Score the free control on the same pairs, never shown to its writer.
                log[q][role] = {
                    "added": result["added"],
                    "skipped": result["skipped"],
                    "splits": mix.separates(rep, candidate, pairs)
                    if result["added"]
                    else [],
                }
            except (EarningsError, ValueError) as exc:
                arms[role] = p
                log[q][role] = {"added": False, "skipped": [str(exc)], "splits": []}
        log[q]["pairs"] = len(pairs)
    return pools, log


def review(records, pools):
    books, keys, index = prior.masked(records, pools)
    split = {}
    mapping = {}
    for name, book in books.items():
        for side in (0, 1):
            role = name + str(side)
            ids = list(book["items"])[side::2]
            split[role] = {
                "instruction": book["instruction"],
                "items": {k: book["items"][k] for k in ids},
            }
            mapping[role] = {k: keys[name][k] for k in ids}
    return split, mapping, index


def advance(records, phase, books, replies, usage, state):
    if phase == "draft":
        p = prior.drafts(records, replies, usage)
        state["drafts"] = p
        following = packet_set(records, p, ("stock", "first"))
        key = digest({q: v.model_dump() if v else None for q, v in p.items()})
    elif phase == "add":
        pools, log = additions(records, state["drafts"], books, replies, usage)
        state.update(pools=pools, log=log)
        following = packet_set(
            records,
            {q: group["first"] for q, group in pools.items()},
            ("double", "hybrid"),
        )
        key = digest(log)
    else:
        pools, log = finish(
            records, state["pools"], state["log"], books, replies, usage
        )
        following, mapping, index = review(records, pools)
        state.update(mapping=mapping, index=index)
        key = digest([mapping, index, log])
    return following, {
        "answers": summary(replies),
        "usage": digest(usage),
        "books": summary(following),
        "mapping": key,
    }


def check(phase, lock):
    require(lock == read(HERE / (phase + "_lock.json")), phase + " drift")


def issue(folder, phase):
    records, books, lock = initial(read(folder / "cases.json"))
    state = {}
    for stage in PHASES:
        if stage == phase:
            write(HERE / (stage + "_lock.json"), lock)
            for name, b in books.items():
                write(folder / (name + ".json"), b)
            return
        check(stage, lock)
        replies = {name: read(folder / (name + "_out.json")) for name in books}
        sizes = prior.measure(books, replies, tokens())
        books, lock = advance(records, stage, books, replies, sizes, state)
    raise ValueError(phase)


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("phase", choices=PHASES)
    args = ap.parse_args()
    issue(args.folder, args.phase)
