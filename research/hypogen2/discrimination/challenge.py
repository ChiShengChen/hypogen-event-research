"""Post-hoc stress test. Simulate an optional challenge with the original budget."""

from collections import Counter
from fractions import Fraction

from research.hypogen2.p4.design import read, require, write
from research_app import receipt_challenge as guard

from .design import HERE, build, live


def run(t, w, drop):
    report = {"target": t.c["issuer"], "event_text": t.c["event"], "horizon": "本期"}
    keep = [i for i in t.all if not drop or i != w]
    p = t.p.model_dump()
    p["rules"] = [p["rules"][i] for i in keep]
    s = guard.Request(context=p)
    expected = t.trace("active", w, excluded=w if drop else None)
    for rows, amount in zip(expected["rows"], expected["answers"], strict=True):
        q = guard.inspect(report, s)["next"]
        require(
            q is not None
            and [[int(r[f.symbol]) for f in t.p.fields] for r in q["rows"]] == rows,
            "question drift",
        )
        s.replies.append(live.Reading(key=q["key"], amount=amount, source="模擬回覆"))
    result = guard.inspect(report, s)

    def original(k):
        return t.ids[keep[int(k[1:]) - 1]]

    require(
        [original(k) for k in result["active"]] == expected["keep"],
        "different singleton",
    )
    audit = result["challenge"]
    entry = {
        "original": expected["status"],
        "warning": bool(audit and audit["matches"]),
        "asked": False,
        "rejected": False,
    }
    if not audit or not audit["next"]:
        return entry
    q = audit["next"]
    rows = [{k: Fraction(v) for k, v in r.items()} for r in q["rows"]]
    amount = live.exact(live.math.evaluate(t.trees[t.ids[w]], rows))
    s.challenge = live.Reading(key=q["key"], amount=amount, source="模擬覆核")
    checked = guard.inspect(report, s)
    require(checked["spent"] <= 3 and len(s.replies) < 2, "budget")
    return entry | {
        "asked": True,
        "rejected": checked["status"] == "conflict",
        "rows": q["rows"],
        "expected": q["predictions"][audit["pick"]],
        "amount": amount,
    }


def replay():
    trials = build(read(HERE / "cases.json"))
    out = {}
    for label, drop in (("full", False), ("truth_absent", True)):
        records = {
            q: {t.ids[w]: run(t, w, drop) for w in t.all} for q, t in trials.items()
        }
        rows = [v for r in records.values() for v in r.values()]
        counts = Counter(x["original"] for x in rows)
        flags = {k: sum(x[k] for x in rows) for k in ("warning", "asked", "rejected")}
        out[label] = {
            "original": dict(counts),
            **flags,
            "extra_rows": sum(len(x.get("rows", [])) for x in rows),
            "events": records,
        }
    return out


def verify():
    result = replay()
    require(result == read(HERE / "challenge.json"), "challenge drift")
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    if args.record:
        result = replay()
        write(HERE / "challenge.json", result)
    else:
        result = verify()
    for label, row in result.items():
        print(label, {k: v for k, v in row.items() if k != "events"})
