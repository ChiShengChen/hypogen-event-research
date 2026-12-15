"""Re-run mirrored formula choices with external arithmetic. See PLAN.md."""

import argparse
import json
from math import isfinite
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from design import EQUIV, FIELDS, MODELS, V4, prices, tasks
from recognition import encode, trials as original_trials

CONDITIONS = ("formula", "addends", "totals", "swapped_totals")
TOKEN_POSITIONS = 192
QUESTION = "\nWhich formula costs less? Reply A or B."


def choice_trials():
    measures = {task["measure"]: task for task in tasks()[::2]}
    for original in original_trials():
        if original["arm"] == "N":
            continue
        task = measures[original["measure"]]
        regime = int(original["arm"][-1])
        fees = prices(task, regime)
        compact = task["target"]
        expanded = compact.replace(task["field"], EQUIV[task["field"]])
        ordered = (expanded, compact) if original["flip"] else (compact, expanded)
        addends = [[fees[field] for field in FIELDS if field in expr] for expr in ordered]
        totals = [sum(terms) for terms in addends]
        assert totals[0] != totals[1]
        values = {
            "formula": (),
            "addends": tuple("+".join(map(str, terms)) for terms in addends),
            "totals": tuple(totals),
            "swapped_totals": tuple(reversed(totals)),
        }
        stem, question, tail = original["prompt"].partition(QUESTION)
        assert question and not tail
        for condition, value in values.items():
            hint = f"\nCost of A: {value[0]}\nCost of B: {value[1]}" if value else ""
            yield {
                **original,
                "condition": condition,
                "prompt": stem + hint + question,
                "totals": totals,
                "correct": "A" if totals[0] < totals[1] else "B",
            }


def infer(weights, model):
    sys.path.insert(0, str(V4))
    import generate

    generate.INP = TOKEN_POSITIONS
    net = generate.Engine(generate.get(weights, model))
    generate.lib.llama_set_n_threads(net.ctx.ctx, 4, 4)
    rows = list(choice_trials())
    try:
        [label_a], [label_b] = net.tok("A"), net.tok("B")
        for row in rows:
            head, tail = encode(model, row["prompt"])
            head_ids, tail_ids = net.tok(head), net.tok(tail)
            pad = TOKEN_POSITIONS - len(head_ids) - len(tail_ids)
            assert pad >= 0
            row["ids"] = head_ids + net.tok(" ") * pad + tail_ids
            row["labels"] = [label_a, label_b]
        for start in range(0, len(rows), 24):
            batch = rows[start : start + 24]
            logits = net.prefill([row["ids"] for row in batch])
            for row, scores in zip(batch, logits, strict=True):
                row.update(logit_a=float(scores[label_a]), logit_b=float(scores[label_b]))
            print(model, start + len(batch), len(rows), flush=True)
    finally:
        net.close()
    return rows


def prediction(row):
    return "A" if row["logit_a"] >= row["logit_b"] else "B"


def summarize(rows):
    expected = list(choice_trials())
    for row, trial in zip(rows, expected, strict=True):
        assert all(row[key] == value for key, value in trial.items())
        assert len(row["ids"]) == TOKEN_POSITIONS and len(set(row["labels"])) == 2
        assert isfinite(row["logit_a"]) and isfinite(row["logit_b"])
    result = {}
    for condition in CONDITIONS:
        cohort = [row for row in rows if row["condition"] == condition]
        index = {(r["measure"], r["flip"], r["arm"]): r for r in cohort}
        assert len(cohort) == len(index) == 72
        wrong = {(m, f, arm) for (m, f, arm), row in index.items() if prediction(row) != row["correct"]}
        margins = []
        for measure in range(18):
            for arm in ("G0", "G1"):
                forward, reverse = (index[measure, flip, arm] for flip in (0, 1))
                compact = (
                    forward["logit_a"] - forward["logit_b"] - reverse["logit_a"] + reverse["logit_b"]
                ) / 2
                margins.append((measure, arm, compact))
        result[condition] = {
            "correct_of_72": 72 - len(wrong),
            "choose_a_of_72": sum(prediction(row) == "A" for row in cohort),
            "switches_of_36": 36 - len({(m, f) for m, f, _ in wrong}),
            "both_orders_and_prices_of_18": 18 - len({m for m, _, _ in wrong}),
            "symmetrized_correct_of_36": sum(
                margin > 0 if arm == "G0" else margin < 0 for _, arm, margin in margins
            ),
            "symmetrized_ties_of_36": sum(margin == 0 for _, _, margin in margins),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", type=Path)
    parser.add_argument("--model", choices=MODELS)
    parser.add_argument("--archive", type=Path, default=HERE / "logits.zip")
    parser.add_argument("--output", type=Path, default=HERE / "results.json")
    args = parser.parse_args()
    if args.weights is not None:
        if args.model is None:
            parser.error("--weights requires --model")
        rows = infer(args.weights, args.model)
        summarize(rows)
        with ZipFile(args.archive, "x") as archive:
            archive.writestr(
                ZipInfo(f"{args.model}.json"), json.dumps(rows, separators=(",", ":"), allow_nan=False),
                compress_type=ZIP_DEFLATED,
            )
        return
    with ZipFile(args.archive) as archive:
        result = {model: summarize(json.loads(archive.read(f"{model}.json"))) for model in MODELS}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
