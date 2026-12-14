"""Post hoc uncached checks after observing letter collapse. Not part of model scoring."""

import sys
from pathlib import Path
from llama_cpp import Llama
from .models import load_file
from .external import read
from .design import MODELS, prompt
from .experiment import write


def audit(folder):
    checks = []
    for name in MODELS:
        model = Llama(
            model_path=str(load_file(name, folder)),
            n_ctx=256,
            n_batch=192,
            n_threads=3,
            n_threads_batch=3,
            seed=150731,
            n_gpu_layers=0,
            verbose=False,
        )

        def tokens(text):
            return model.tokenize(text.encode(), add_bos=False)

        a, b = tokens("A")[0], tokens("B")[0]
        rows = read(name)
        for i in (0, 1, 192, 193, 382, 383):
            row = rows[i]
            counts = [int(row[k]) for k in ("n00", "n01", "n10", "n11")]
            seq = tokens(" ") * int(row["padding"]) + tokens(
                prompt(counts, int(row["swap"]))
            )
            assert len(seq) == 160
            model.reset()
            model.eval(seq)
            scores = model._ctx.get_logits()
            answer = "A" if scores[a] >= scores[b] else "B"
            assert answer == row["answer"]
            checks.append(
                dict(
                    model=name,
                    row=i,
                    letter=answer,
                    delta_A=scores[a] - float(row["logit_A"]),
                    delta_B=scores[b] - float(row["logit_B"]),
                )
            )
        model.close()
    write("logit_audit", checks)


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
