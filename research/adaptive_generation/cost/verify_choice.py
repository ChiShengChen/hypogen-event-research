"""Optional native audit. Re-evaluate one A/B decision per model with no sibling sequences."""

import json
import sys
from zipfile import ZipFile
from design import HERE, MODELS, V4
from recognition import encode

sys.path.insert(0, str(V4))
import llama_cpp
from fetch import get

audit = {}
with ZipFile(HERE / "results/choice.zip") as archive:
    for key in MODELS:
        model = llama_cpp.Llama(
            model_path=get(sys.argv[1], key),
            n_ctx=256,
            logits_all=True,
            n_threads=6,
            n_threads_batch=6,
            verbose=False,
        )
        tok = lambda s: model.tokenize(s.encode(), add_bos=False, special=True)
        rows = json.loads(archive.read(f"choice-{key}.json"))
        assert len(rows) == 108
        for row in rows:
            x, y = encode(key, row["prompt"])
            assert tok(x) + tok(" ") * row["pad"] + tok(y) == row["ids"]
            assert tok("A") + tok("B") == row["labels"] and len(row["labels"]) == 2
        example = rows[1]
        model.eval(example["ids"])
        a, b = [float(model.scores[model.n_tokens - 1, i]) for i in example["labels"]]
        audit[key] = dict(
            count=len(rows),
            single_margin=a - b,
            batch_margin=example["A"] - example["B"],
        )
        print(key, audit[key], flush=True)
        assert a > b and example["A"] > example["B"]
        model.close()
print(audit)
(HERE / "results/choice_audit.json").write_text(json.dumps(audit, indent=2) + "\n")
