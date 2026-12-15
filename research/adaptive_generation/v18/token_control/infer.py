"""Optional CPU run. Use only local GGUF files with hashes frozen in the V4 runner."""

import argparse
import json
import sys
from pathlib import Path

from design import BUDGET, MODELS, V4, trials, frame


def evaluate(folder, model, destination):
    sys.path.insert(0, str(V4))
    import generate as v4
    v4.INP = BUDGET
    engine = v4.Engine(v4.get(folder, model))
    v4.lib.llama_set_n_threads(engine.ctx.ctx, 3, 3)
    try:
        [a], [b] = engine.tok("A"), engine.tok("B")
        raw = []
        for trial in trials():
            left, right = frame(model, trial["prompt"])
            x, y = engine.tok(left), engine.tok(right)
            pad = BUDGET - len(x) - len(y)
            assert pad >= 0
            ids = x + engine.tok(" ") * pad + y
            if trial["arm"] == "contrast":
                assert pad == raw[-1]["pad"] and ids != raw[-1]["ids"]
            raw.append(dict(ids=ids, pad=pad, a=a, b=b))
        for i in range(0, len(raw), 24):
            rows = raw[i:i+24]
            logits = engine.prefill([r["ids"] for r in rows])
            for row, ll in zip(rows, logits, strict=True):
                pick = int(ll.argmax())
                row.update(top=pick, piece=engine.net.detokenize([pick], special=True).hex(),
                           A=float(ll[a]), B=float(ll[b]), top_logit=float(ll[pick]))
            print(model, i + len(rows), flush=True)
        digest = v4.MODELS[model][-1]
    finally:
        engine.close()
    dest = destination / f"{model}.jsonl"
    with dest.open("x") as handle:
        for trial, item in zip(trials(), raw, strict=True):
            handle.write(json.dumps(dict(**trial, **item, weights=digest),
                                    allow_nan=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("weights", type=Path)
    p.add_argument("destination", type=Path)
    args = p.parse_args()
    args.destination.mkdir(exist_ok=True, parents=True)
    for key in MODELS:
        evaluate(args.weights, key, args.destination)
