"""Offline deterministic scoring. Model and tokenizer libraries are unnecessary."""

from collections import Counter
from pathlib import Path
import argparse
from hashlib import sha256
import json
import math

from .design import BUDGET, HERE, MODELS, INSTRUCTIONS, EVENTS, trials

WEIGHTS = {
    "qwen": "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046",
    "llama": "6f85a640a97cf2bf5b8e764087b1e83da0fdb51d7c9fab7d0fece9385611df83",
}


def verify(rows, model):
    for index, (expected, row) in enumerate(zip(trials(), rows, strict=True)):
        assert all(row[k] == value for k, value in expected.items())
        assert row["weights"] == WEIGHTS[model]
        assert row["a"] != row["b"]
        assert len(row["ids"]) == BUDGET and 0 <= row["pad"] < BUDGET
        assert all(type(token) is int and token >= 0 for token in row["ids"])
        if index % 2:
            direct = rows[index - 1]
            assert direct["pad"] == row["pad"]
            assert direct["ids"] != row["ids"]
        assert all(math.isfinite(row[k]) for k in ("A", "B", "top_logit"))
        assert row["top_logit"] >= max(row["A"], row["B"])
        if row["top"] in (row["a"], row["b"]):
            top_label = "A" if row["top"] == row["a"] else "B"
            assert row["top_logit"] == row[top_label]
            assert bytes.fromhex(row["piece"]) == top_label.encode()


def predict(row, decoder):
    if decoder == "greedy":
        return {row["a"]: "A", row["b"]: "B"}.get(row["top"], "?")
    assert decoder == "binary"
    if row["A"] == row["B"]:
        return "?"
    return "A" if row["A"] > row["B"] else "B"


def stats(rows, decoder):
    picks = [predict(r, decoder) for r in rows]
    ok = [p == r["gold"] for p, r in zip(picks, rows, strict=True)]
    # Every event-regime pair was presented in both orders, with the correct letter reversed.
    robust = [int(ok[i] and ok[i + 1]) for i in range(0, len(ok), 2)]
    return dict(
        valid=sum(p != "?" for p in picks),
        choices=dict(Counter(picks)),
        correct=sum(ok),
        correct_by_order=[sum(ok[f::2]) for f in (0, 1)],
        correct_by_gold={
            s: sum(hit for hit, r in zip(ok, rows, strict=True) if r["gold"] == s) for s in "AB"
        },
        both_orders_correct=sum(robust),
        robust_events=robust,
        both_orders_and_regimes=sum(a and b for a, b in zip(robust[::2], robust[1::2], strict=True)),
    )


def summarize(rows, decoder):
    arms = {key: stats([row for row in rows if row["arm"] == key], decoder) for key in INSTRUCTIONS}
    direct, contrast = (arm["robust_events"] for arm in arms.values())
    delta = [y - x for x, y in zip(direct, contrast, strict=True)]
    return dict(**arms, contrast_wins=delta.count(1), direct_wins=delta.count(-1), ties=delta.count(0))


def evaluate(folder=HERE):
    output = {}
    for model in MODELS:
        path = folder / (model + ".jsonl")
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        assert len(rows) == len(EVENTS) * 2 * 2 * 2
        verify(rows, model)
        output[model] = dict(
            n=len(rows),
            input_tokens=len(rows) * BUDGET,
            predicted_tokens=len(rows),
            padding_range=[min(r["pad"] for r in rows), max(r["pad"] for r in rows)],
            sha256=sha256(path.read_bytes()).hexdigest(),
            binary=summarize(rows, "binary"),
            greedy=summarize(rows, "greedy"),
        )
    return output


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path, nargs="?", default=HERE)
    print(json.dumps(evaluate(cli.parse_args().folder), indent=2))
