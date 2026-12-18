"""Rebuild the two masked first-check comparisons. No outcomes or later evidence."""

import hashlib
import json
from pathlib import Path

from research_app.active_forecast import gaps
from research_app.hypothesis_route import draft

from .cases import cases

HERE = Path(__file__).parent


def ballots():
    rows = cases()
    order = sorted(
        rows, key=lambda r: hashlib.sha256(("h2/" + r["id"]).encode()).hexdigest()
    )
    left = {r["id"] for r in order[::2]}
    a, b, key = [], [], []
    for i, event in enumerate(rows, 1):
        c = event["card"]
        old = gaps(c)
        query = draft({"forecast_translation": {"cards": [c]}}, c["id"], 1)["next"]
        pair = [query["question"], old["question"] + " " + old["inputs"]]
        if event["id"] not in left:
            pair.reverse()
        info = {"i": i, "question": c["question"], "alternative": c.get("rival")}
        a.append({**info, "A": pair[0], "B": pair[1]})
        b.append({**info, "A": pair[1], "B": pair[0]})
        key.append("A" if event["id"] in left else "B")
    return a, b, key


if __name__ == "__main__":
    for name, data in zip(("first", "second"), ballots()[:2], strict=True):
        print(
            name,
            hashlib.sha256(json.dumps(data, ensure_ascii=False).encode()).hexdigest(),
        )


def decode():
    """Only strict preferences in both opposite presentations count as a win."""
    a, b, key = ballots()
    raw = json.loads((HERE / "votes.json").read_bytes())
    for presentation, fingerprint in zip([a, b], raw["hashes"], strict=True):
        if (
            hashlib.sha256(
                json.dumps(presentation, ensure_ascii=False).encode()
            ).hexdigest()
            != fingerprint
        ):
            raise ValueError("Question text changed; do not reuse these votes")
    first, second = raw["votes"]
    records = []
    for i, (event, code, l, r) in enumerate(
        zip(cases(), key, first, second, strict=True), 1
    ):
        other = "B" if code == "A" else "A"
        for v in (l, r):
            if v["i"] != i or not {v["A"], v["B"]} <= {0, 1, 2}:
                raise ValueError("Invalid score")
            winner = "T" if v["A"] == v["B"] else max(("A", "B"), key=v.get)
            if winner != v["winner"]:
                raise ValueError("Inconsistent vote")
        current = [l[code], r[other]]
        old = [l[other], r[code]]
        pair = [s - t for s, t in zip(current, old, strict=True)]
        result = (
            "original"
            if min(pair) > 0
            else "accounting"
            if max(pair) < 0
            else "unresolved"
        )
        records.append(
            {
                "i": i,
                "id": event["id"],
                "source": event["source"],
                "first_key": code,
                "original": current,
                "accounting": old,
                "result": result,
                "copy_matches": a[i - 1][code] == event["card"]["public_check"],
                "cited": bool(event["card"]["evidence_ids"]),
            }
        )
    return records
