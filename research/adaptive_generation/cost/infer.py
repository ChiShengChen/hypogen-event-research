"""CLI for the frozen open-weight models used in V4. The offline scorer needs no llama.cpp."""
from pathlib import Path
import argparse
import json
import sys
import time

from design import ARMS, HERE, MODELS, V4, prompt, seed, tasks

sys.path.insert(0, str(V4))
import generate as v4
import numpy as np

# Use the V4 decoder unchanged, with an increased fixed prefill length.
v4.INP = 192
v4.GEN = 24


def package(engine, model, t, arm):
    a, b = prompt(model, t, arm)
    x, y = engine.tok(a), engine.tok(b)
    pad = v4.INP - len(x) - len(y)
    assert pad >= 0, (model, t["id"], arm, pad)
    return dict(model=model, task=t["id"], arm=arm, seed=seed(model, t), pad=pad,
                input=x + engine.tok(" ") * pad + y)


def sentinel(engine, rows):
    a, b = rows[1]["input"], rows[2]["input"]
    assert len(a) == len(b) and rows[1]["pad"] == rows[2]["pad"]
    delta = next(j for j, (x, y) in enumerate(zip(a, b)) if x != y)
    c = list(b)
    c[delta + 1:delta + 5] = engine.tok("7") * 4
    old = engine.prefill([a, b])
    new = engine.prefill([a, c])
    keep, change = [float(d) for d in abs(old - new).max(axis=1)]
    assert keep < 1e-4 and change > 1e-3
    return dict(neighbor=change, unchanged=keep)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("weights", type=Path)
    cli.add_argument("model", choices=MODELS)
    cli.add_argument("--check-lengths", action="store_true")
    cli.add_argument("--out", type=Path, default=HERE / "logs")
    cli.add_argument("--threads", type=int, default=4)
    args = cli.parse_args()
    start = time.monotonic()
    key = args.model
    eng = v4.Engine(v4.get(args.weights, key))
    v4.lib.llama_set_n_threads(eng.ctx.ctx, args.threads, args.threads)
    try:
        items = [package(eng, key, t, arm) for t in tasks() for arm in ARMS]
        print(key, len(items), min(i["pad"] for i in items), max(i["pad"] for i in items), flush=True)
        for i in range(0, len(items), len(ARMS)):
            assert items[i+1]["pad"] == items[i+2]["pad"]
        if args.check_lengths:
            return
        args.out.mkdir(exist_ok=True, parents=True)
        isolation = sentinel(eng, items)
        for pos in range(0, len(items), v4.MAXSEQ):
            path = args.out / f"{key}-{pos:03d}.json"
            if path.exists():
                continue
            rows = eng.complete(items[pos:pos+v4.MAXSEQ])
            for r in rows:
                assert eng.net.detokenize(r["output"], special=True).decode("utf-8", "replace") == r["raw"]
                assert len(r["input"]) == v4.INP and len(r["output"]) == v4.GEN
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(rows=rows, isolation=isolation), separators=(",", ":")) + "\n")
            tmp.replace(path)
            print(key, pos, round(time.monotonic() - start, 1), flush=True)
    finally:
        eng.close()


if __name__ == "__main__":
    main()
