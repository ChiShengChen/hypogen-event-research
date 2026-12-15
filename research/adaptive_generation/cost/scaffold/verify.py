"""Re-tokenize every receipt and replay one mirrored measure without batching."""

import argparse
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from run import HERE, MODELS, TOKEN_POSITIONS, V4, encode, prediction, summarize


def verify(archive, weights):
    sys.path.insert(0, str(V4))
    import llama_cpp
    from fetch import get

    audit = {}
    for key in MODELS:
        rows = json.loads(archive.read(f"{key}.json"))
        summarize(rows)
        with ZipFile(HERE.parent / "results" / "choice.zip") as prior_archive:
            prior = json.loads(prior_archive.read(f"choice-{key}.json"))
        archive_by_case = {
            (row["measure"], row["flip"], row["arm"]): row for row in prior if row["arm"] != "N"
        }
        baseline_disagreements = 0
        for row in rows:
            if row["condition"] != "formula":
                continue
            original = archive_by_case[row["measure"], row["flip"], row["arm"]]
            assert row["prompt"] == original["prompt"] and row["ids"] == original["ids"]
            assert row["labels"] == original["labels"]
            prior_choice = "A" if original["A"] >= original["B"] else "B"
            baseline_disagreements += prediction(row) != prior_choice
        model = llama_cpp.Llama(
            model_path=get(weights, key), n_ctx=256, logits_all=True,
            n_threads=4, n_threads_batch=4, verbose=False,
        )
        disagreements = []
        margins = []
        replayed = 0
        try:
            def tokens(value):
                return model.tokenize(value.encode(), add_bos=False, special=True)

            for row in rows:
                left, right = (tokens(text) for text in encode(key, row["prompt"]))
                padding = TOKEN_POSITIONS - len(left) - len(right)
                assert row["ids"] == left + tokens(" ") * padding + right
                assert row["labels"] == tokens("A") + tokens("B")
                if row["measure"] != 0:
                    continue
                model.reset()
                model.eval(row["ids"])
                a, b = (float(model.scores[model.n_tokens - 1, label]) for label in row["labels"])
                observed = "A" if a >= b else "B"
                replayed += 1
                margins.append(abs((a - b) - (row["logit_a"] - row["logit_b"])))
                if observed != prediction(row):
                    disagreements.append([row["condition"], row["arm"], row["flip"]])
        finally:
            model.close()
        audit[key] = {
            "retokenized": len(rows), "replayed_one_at_a_time": replayed,
            "baseline_label_disagreements_out_of_72": baseline_disagreements,
            "largest_margin_difference": max(margins), "label_disagreements": disagreements,
        }
        print(key, audit[key], flush=True)
    return audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("--archive", type=Path, default=HERE / "logits.zip")
    args = parser.parse_args()
    with ZipFile(args.archive) as source:
        audit = verify(source, args.weights)
    (HERE / "audit.json").write_text(json.dumps(audit, indent=2) + "\n")
