"""Release only the chosen bills to calculators, and anonymous wording to reviewers."""

from pathlib import Path

from research.hypogen2.rebuild import design as d
from research_app import receipt_probe as probe

HERE = Path(__file__).parent


def trials():
    return d.original.build(d.read(HERE / "cases.json"))


def setup(t, drop):
    report = {"target": t.c["issuer"], "event_text": t.c["event"], "horizon": "本期"}
    p = t.p.model_dump()
    if drop is not None:
        p["rules"].pop(drop)
    return report, d.repair.old.Request(context=p)


def packets():
    books = {"even": {}, "odd": {}}
    items = {}
    uses = {}
    gold = {}
    for n, (tag, t) in enumerate(trials().items(), 1):
        report, s = setup(t, 0)
        questions = []
        for method, inspect in (("prior", d.policy.inspect), ("joint", probe.inspect)):
            a = inspect(report, s)
            q = a["next"]
            d.require(q is not None, "no first question")
            visible = {"event": t.c["event"], "question": q["question"]}
            key = d.digest(visible)
            items[key] = visible
            uses[tag + "/" + method] = key
            if method == "prior":
                continue
            while q is not None:
                questions.append(q)
                reply = d.live.Reading(
                    key=q["key"],
                    source="模擬精確回覆",
                    amount=d.answer(t.trees[t.ids[0]], q),
                )
                if a["next"]:
                    s.replies.append(reply)
                else:
                    s.challenge = reply
                a = inspect(report, s)
                q = a["next"] or (a["challenge"] or {}).get("next")
        books["odd" if n % 2 else "even"][tag] = {
            "event": t.c["event"],
            "clause": t.rules[0][0],
            "bills": [x["question"] for x in questions],
        }
        gold[tag] = [d.answer(t.trees[t.ids[0]], x) for x in questions]
    mapping = {}
    for role in ("stone", "reed"):
        keys = d.original.permute(list(items), ["probe", role])
        mapping[role] = {f"P{i:02}": k for i, k in enumerate(keys, 1)}
        books[role] = {i: items[k] for i, k in mapping[role].items()}
    return books, mapping, uses, gold


def lock(books):
    return {
        "cases": d.digest(d.read(HERE / "cases.json")),
        "books": {name: d.digest(book) for name, book in books.items()},
    }


def review(answers):
    books, mapping, uses, gold = packets()
    d.require(lock(books) == d.read(HERE / "lock.json"), "changed packets")
    d.require(set(answers) == set(books), "invalid groups")
    for role, book in books.items():
        d.require(set(answers[role]) == set(book), role)
    differences = {}
    for role in ("even", "odd"):
        for tag, amounts in answers[role].items():
            d.require(
                isinstance(amounts, list)
                and len(amounts) == len(gold[tag])
                and all(isinstance(v, str) for v in amounts),
                "submitted amounts",
            )
            if amounts != gold[tag]:
                differences[tag] = {"submitted": amounts, "expected": gold[tag]}
    votes = {}
    for role, keys in mapping.items():
        for tag, k in keys.items():
            a, b = answers[role][tag]
            d.require(all(type(x) is int and x in (0, 1) for x in [a, b]), "vote")
            votes.setdefault(k, []).append([a, b])
    return {
        "bills": sum(map(len, gold.values())),
        "differences": differences,
        "unique": len(votes),
        "disagreements": sum(v[0] != v[1] for v in votes.values()),
        "accepted": {
            method: sum(
                all(all(x) for x in votes[k])
                for name, k in uses.items()
                if name.endswith("/" + method)
            )
            for method in ("prior", "joint")
        },
    }


if __name__ == "__main__":
    import sys

    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True)
    books, *_ = packets()
    for role, book in books.items():
        d.write(out / (role + ".json"), book)
    d.write(HERE / "lock.json", lock(books))
    print({name: len(v) for name, v in books.items()})
