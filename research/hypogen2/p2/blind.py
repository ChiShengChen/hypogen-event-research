"""Generate two de-identified review forms. This module never settles a new case."""

import json
from pathlib import Path

from .design import (
    ARMS,
    CODES,
    HERE,
    WRITERS,
    assignments,
    h,
    lock,
    ordering,
    packets,
    read,
    render,
)

JUDGES = ("j1", "j2")
LETTERS = "ABC"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def write(path, data):
    value = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if path.exists():
        require(
            path.read_text(encoding="utf8") == value, f"Refusing to replace {path.name}"
        )
    else:
        with path.open("x", encoding="utf8") as stream:
            stream.write(value)


def ordered(rows, expected):
    require(
        [r["id"] for r in rows] == [r["id"] for r in expected],
        "missing, duplicate or reordered rows",
    )


def outputs(batches, answers):
    require(set(answers) == set(WRITERS), "wrong set of analysts")
    require(lock(batches) == read(HERE / "lock.json"), "design changed after lock")
    schedule = assignments()
    mapped = {k: {} for k in schedule}
    for w, rows in answers.items():
        ordered(rows, batches[w])
        for r in rows:
            sid = r["id"]
            require(
                set(r) == {"id", "pick", "sign", "test"}
                and r["pick"] in tuple(CODES)
                and r["sign"] in ("+", "-")
                and r["test"].strip()
                and "\n" not in r["test"],
                f"bad decision {w}/{sid}",
            )
            mapped[sid][schedule[sid][w]] = {k: r[k] for k in ("pick", "sign", "test")}
    return mapped


def sequence(j, sid):
    choices = ordering(ARMS, "presentation-" + sid)
    return choices if j == JUDGES[0] else choices[::-1]


def forms(batches, answers):
    mapped = outputs(batches, answers)
    events = {r["id"]: r["event"] for r in batches[WRITERS[0]]}
    ids = ordering(mapped, "ballot-cases")
    return {
        j: [
            {
                "id": k,
                "event": events[k],
                **{
                    l: mapped[k][a]
                    for l, a in zip(LETTERS, sequence(j, k), strict=True)
                },
            }
            for k in (ids if j == JUDGES[0] else ids[::-1])
        ]
        for j in JUDGES
    }


def validate_votes(ballots, votes):
    require(set(votes) == set(JUDGES), "wrong set of judges")
    by_case = {}
    for j, rows in votes.items():
        ordered(rows, ballots[j])
        for r in rows:
            sid = r["id"]
            best = r["best"]
            require(
                set(r) == {"id", "best", "reason"}
                and best
                and r["reason"].strip()
                and best == "".join(l for l in LETTERS if l in best),
                f"invalid best set {j}/{sid}",
            )
            by_case.setdefault(sid, {})[j] = [
                sequence(j, sid)[LETTERS.index(l)] for l in best
            ]
    return by_case


def tokens(batches, answers):
    # Optional audit, the main replay needs no tokenizer or remote fetch.
    import tiktoken

    enc = tiktoken.get_encoding("o200k_base")
    report = {}
    for direction, source, cap in (("in", batches, 400), ("out", answers, 200)):
        for w, rows in source.items():
            counts = [len(enc.encode(render([r]).strip())) for r in rows]
            require(max(counts) <= cap, f"{direction}/{w} token cap exceeded")
            report.setdefault(w, {})[direction] = counts
    return report


def prepare(folder):
    folder = Path(folder)
    batches = packets()
    answers = {w: read(folder / f"{w}.json") for w in WRITERS}
    ballots = forms(batches, answers)
    prompts = read(HERE / "prompts.json")
    for j, items in ballots.items():
        (folder / f"{j}.txt").write_text(
            prompts["common"] + "\n" + prompts["judge"] + "\n" + render(items),
            encoding="utf8",
        )
    archive = {
        "answers": answers,
        "visible_tokens": tokens(batches, answers),
        "ballots": {j: h(v) for j, v in ballots.items()},
    }
    write(HERE / "decisions.json", archive)


def seal(folder):
    votes = {j: read(Path(folder) / f"{j}.json") for j in JUDGES}
    archive = read(HERE / "decisions.json")
    ballots = forms(packets(), archive["answers"])
    require(
        {j: h(rows) for j, rows in ballots.items()} == archive["ballots"],
        "modified review packet",
    )
    validate_votes(ballots, votes)
    write(HERE / "votes.json", {"decisions_digest": h(archive), "votes": votes})
