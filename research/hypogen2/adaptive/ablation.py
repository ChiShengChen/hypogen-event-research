"""Exploratory separation of hard-failure recovery from replacing an accepted candidate."""

import json
from collections import Counter

from research.hypogen2.p4.design import read, require
from research_app import adaptive_selection

from .audit import stage_two
from .design import HERE
from .score import sign_flip


def diagnose(result):
    rows = result["cases"]
    groups = Counter()
    before = extra = 0
    mixed = correct = 0
    fallback = {}
    for k, row in rows.items():
        i, o, second_in, second_out = row["tokens"]
        before += i + o
        retry = row["routing"]["action"] == "rethink" and second_in > 0
        if retry:
            extra += second_in + second_out
        p = row["pass"]
        fallback[k] = p["adaptive"] if retry else p["normalized"]
        if row["action"] == "replace":
            groups[
                "both"
                if p["normalized"] and p["adaptive"]
                else "new_only"
                if p["adaptive"]
                else "old_only"
                if p["normalized"]
                else "neither"
            ] += 1
        if 0 < row["uniform"] < 1:
            mixed += 1
            correct += int(p["adaptive"])
    pairs = range(1, 51)
    paired = [
        sum(
            int(rows[k]["pass"]["adaptive"]) - int(fallback[k])
            for k in [f"{p:02}a", f"{p:02}b"]
        )
        for p in pairs
    ]
    return {
        "retry_only": {
            "hits": sum(fallback.values()),
            "pairs": sum(fallback[f"{p:02}a"] and fallback[f"{p:02}b"] for p in pairs),
            "calls": len(rows)
            + sum(
                r["routing"]["action"] == "rethink" and r["tokens"][2] > 0
                for r in rows.values()
            ),
            "tokens": before + extra,
            "token_ratio": (before + extra) / before,
        },
        "replacements": dict(groups),
        "mixed_pools": mixed,
        "mixed_hits": correct,
        "adaptive_vs_retry_only_p": sign_flip(paired),
    }


class RetryOnly:
    def __init__(self, case):
        self.case = case
        self.calls = 0

    def _generate(self, schema, prompt, data):
        self.calls += 1
        if self.calls == 1:
            return self.case["direct"]
        require(
            data["prior"] is None and self.case.get("follow") is not None,
            "unexpected request",
        )
        return self.case["follow"]


def replay_retry_only(result):
    lock, _, _, cases = stage_two()
    require(lock == read(HERE / "review_lock.json"), "frozen audit")
    for k, case in cases.items():
        adapter = RetryOnly(case)
        pool = adaptive_selection.generate(
            case["report"], adapter, adaptive_selection.Generate(replace_cost=1.0)
        )
        row = result["cases"][k]
        picked = next(
            (
                c["route"]
                for c in pool["candidates"]
                if c["id"] == pool["suggestion"]["id"]
            ),
            None,
        )
        require(
            picked == (row["methods"]["normalized"] or row["methods"]["adaptive"]),
            "choice changed",
        )
        require(
            adapter.calls == 1 + int(row["routing"]["action"] == "rethink"),
            "cost changed",
        )
    return diagnose(result)


if __name__ == "__main__":
    data = replay_retry_only(read(HERE / "results.json"))
    require(data == read(HERE / "ablation.json"), "ablation changed")
    print(json.dumps(data, indent=2))
