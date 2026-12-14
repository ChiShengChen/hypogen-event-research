"""Controlled sign-graph completion. Public weights are never committed."""

import argparse, csv, hashlib, pathlib, time, urllib.request
import numpy as np
from .design import MODELS, prompt, draw

OUT = pathlib.Path(__file__).parent / "results"


def load_file(name, folder):
    repo, rev, file, digest = MODELS[name]
    folder.mkdir(exist_ok=True, parents=True)
    path = folder / (name + ".gguf")
    if not path.exists():
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(
            f"https://huggingface.co/{repo}/resolve/{rev}/{file}", tmp
        )
        tmp.rename(path)
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError("Weight digest mismatch")
    return path


def run(name, folder):
    from llama_cpp import Llama

    model = Llama(
        model_path=str(load_file(name, folder)),
        n_ctx=256,
        n_batch=192,
        n_threads=3,
        n_threads_batch=3,
        verbose=False,
        seed=150731,
        n_gpu_layers=0,
    )
    tok = lambda text: model.tokenize(text.encode(), add_bos=False)
    pad, aa, bb = [tok(x) for x in (" ", "A", "B")]
    assert len(aa) == len(bb) == len(pad) == 1
    print(name, "start", aa, bb, pad, flush=True)
    prev = []
    with (OUT / (name + ".csv")).open("w", newline="") as stream:
        wr = csv.writer(stream, lineterminator="\n")
        wr.writerow(
            [
                "id",
                "edge",
                "swap",
                "n00",
                "n01",
                "n10",
                "n11",
                "padding",
                "logit_A",
                "logit_B",
                "answer",
                "failure",
            ]
        )
        for index in range(8000, 8064):
            tables = draw(index)[4]
            for j, counts in enumerate(tables):
                for swap in range(2):
                    seq = tok(prompt(counts, swap))
                    padding = 160 - len(seq)
                    try:
                        if padding < 0:
                            raise ValueError("Input too long")
                        # Only reuse a token-identical prefix. Always evaluate the last token.
                        tokens = pad * padding + seq
                        common = 0
                        while (
                            common < 159
                            and common < len(prev)
                            and tokens[common] == prev[common]
                        ):
                            common += 1
                        model.n_tokens = common
                        model.eval(tokens[common:])
                        prev = tokens
                        logits = model._ctx.get_logits_ith(-1)
                        a, b = float(logits[aa[0]]), float(logits[bb[0]])
                        if a == b == 0:
                            raise AssertionError("No live logits")
                        if not np.isfinite(a + b):
                            raise ArithmeticError()
                        tail = [a, b, "A" if a >= b else "B", ""]
                    except (ValueError, ArithmeticError, RuntimeError) as e:
                        prev = []
                        tail = ["", "", "", type(e).__name__]
                    wr.writerow([index, j, swap, *counts, padding, *tail])
                    stream.flush()
            stream.flush()
            if index % 8 == 7:
                print(index, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=list(MODELS))
    parser.add_argument("folder", type=pathlib.Path)
    args = parser.parse_args()
    start = time.perf_counter()
    run(args.model, args.folder)
    print("Seconds including load", round(time.perf_counter() - start, 2))
