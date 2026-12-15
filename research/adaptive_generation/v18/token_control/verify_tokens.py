"""Optional tokenizer-level replay on the exact local models, without generation."""

import sys
import json
from pathlib import Path

from design import HERE, MODELS, V4, frame, trials

sys.path.insert(0, str(V4))
from fetch import get
import llama_cpp


def verify(weights):
    for model in MODELS:
        net = llama_cpp.Llama(
            model_path=get(weights, model), n_ctx=256, n_threads=2, verbose=False, vocab_only=True
        )
        try:

            def tok(value):
                return net.tokenize(value.encode(), special=True, add_bos=False)

            rows = [json.loads(line) for line in (HERE / f"{model}.jsonl").read_text().splitlines()]
            for trial, row in zip(trials(), rows, strict=True):
                x, y = frame(model, trial["prompt"])
                assert tok(x) + tok(" ") * row["pad"] + tok(y) == row["ids"]
                assert tok("A") == [row["a"]] and tok("B") == [row["b"]]
                assert net.detokenize([row["top"]], special=True).hex() == row["piece"]
            print(model, len(rows), "prompt IDs and top tokens verified")
        finally:
            net.close()


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
