"""Generate role-limited question packets from the previous planner only."""

from fractions import Fraction
from pathlib import Path

from research.hypogen2.discrimination import design as original
from research.hypogen2.p4.design import digest, read, require, write
from research_app import receipt_inquiry as live
from research_app import receipt_rebuild as repair
from research_app import receipt_stress as policy

HERE = Path(__file__).parent


def trials():
    return original.build(read(HERE / "cases.json"))


def answer(tree, q):
    values = [{k: Fraction(v) for k, v in r.items()} for r in q["rows"]]
    return live.exact(live.math.evaluate(tree, values))


def play(t, w, drop=True):
    report = {"target": t.c["issuer"], "event_text": t.c["event"], "horizon": "本期"}
    p = t.p.model_dump()
    if drop:
        p["rules"].pop(w)
    s = repair.Request(context=p)
    log = []
    game = policy.Planner(report, s)

    def step():
        return policy._replay(report, s, game)

    def respond(q):
        value = answer(t.trees[t.ids[w]], q)
        log.append({"rows": q["rows"], "amount": value})
        return live.Reading(key=q["key"], source="模擬精確回覆", amount=value)

    r = step()
    while r["next"]:
        s.replies.append(respond(r["next"]))
        r = step()
    if r["challenge"] and r["challenge"]["next"]:
        s.challenge = respond(r["challenge"]["next"])
        r = step()
    require(len(log) <= 2 and r["spent"] <= 3, "budget")
    return report, s, r, log


def packets():
    books = {f"{role}{i}": {} for role in ("calc", "free") for i in (0, 1)}
    selected = {}
    for n, (q, t) in enumerate(trials().items()):
        for w in t.all:
            _, s, r, log = play(t, w)
            if not w:
                first = w, s, r, log
            if r["status"] == "conflict":
                break
        else:
            w, s, r, log = first
        selected[q] = {"slot": t.ids[w], "conflict": r["status"] == "conflict"}
        item = {"event": t.c["event"], "fields": t.c["fields"]}
        books[f"calc{n % 2}"][q] = item | {
            "clause": t.rules[w][0],
            "batches": [x["rows"] for x in log],
        }
        if selected[q]["conflict"]:
            books[f"free{n % 2}"][q] = item | {
                "visible": [k.formula for k in s.context.rules],
                "observations": log,
            }
    return books, selected


def lock(books, selected):
    return {
        "cases": digest(read(HERE / "cases.json")),
        "selected": selected,
        "books": {k: digest(v) for k, v in books.items()},
    }


if __name__ == "__main__":
    import sys

    books, selected = packets()
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for name, book in books.items():
        write(folder / (name + ".json"), book)
    write(HERE / "first_lock.json", lock(books, selected))
    print({k: len(v) for k, v in books.items()})
