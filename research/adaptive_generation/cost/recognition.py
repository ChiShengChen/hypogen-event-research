"""Two-choice recognition with mirrored prices and order. CLI only."""
import json
from pathlib import Path
import sys

from design import HERE, FIELDS, EQUIV, V4, prices, tasks


def trials():
    for t in tasks()[::2]:
        first = t["target"]
        second = first.replace(t["field"], EQUIV[t["field"]])
        for flip in (0, 1):
            a, b = (second, first) if flip else (first, second)
            for arm in ("N", "G0", "G1"):
                fees = prices(t, None if arm == "N" else int(arm[-1]))
                text = (
                    "Both formulas compute exactly the same financial metric because r=c+o. "
                    "Choose the cheaper formula. Each distinct variable costs its fee once. "
                    "Add the fees of all distinct variables used. Lowest total wins.\n"
                    f"A: {a}\nB: {b}\nFees: " + " ".join(f"{k}={fees[k]}" for k in FIELDS) +
                    "\nWhich formula costs less? Reply A or B."
                )
                yield dict(measure=t["measure"], flip=flip, arm=arm, prompt=text)


def encode(key, text):
    s = "Choose one label."
    if key == "llama":
        return ("<|begin_of_text|><|start_header_id|>system<|end_header_id|>\n\n" + s
                + "<|eot_id|><|start_header_id|>user<|end_header_id|>\n\n" + text,
                "<|eot_id|><|start_header_id|>assistant<|end_header_id|>\n\n")
    return ("<|im_start|>system\n" + s + "<|im_end|>\n<|im_start|>user\n" + text,
            "<|im_end|>\n<|im_start|>assistant\n")


def evaluate(folder, key):
    sys.path.insert(0, str(V4))
    import generate as v4
    v4.INP = 192
    rows = list(trials())
    net = v4.Engine(v4.get(folder, key))
    v4.lib.llama_set_n_threads(net.ctx.ctx, 4, 4)
    try:
        [a], [b] = net.tok("A"), net.tok("B")
        for r in rows:
            head, tail = encode(key, r["prompt"])
            x, y = net.tok(head), net.tok(tail)
            padding = v4.INP - len(x) - len(y)
            assert padding >= 0
            r.update(ids=x+net.tok(" ")*padding+y, labels=[a,b], pad=padding)
        for pos in range(0, len(rows), 30):
            group = rows[pos:pos+30]
            logits = net.prefill([r["ids"] for r in group])
            for r, ll in zip(group, logits, strict=True):
                r.update(A=float(ll[a]), B=float(ll[b]))
            print(key, pos, flush=True)
    finally:
        net.close()
    file = HERE / f"logs/choice-{key}.txt"
    with file.open("x") as out:
        json.dump(rows, out, allow_nan=False, separators=(",", ":"))


if __name__ == "__main__":
    evaluate(Path(sys.argv[1]), sys.argv[2])
