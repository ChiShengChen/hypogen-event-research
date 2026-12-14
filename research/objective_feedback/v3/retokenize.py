"""Optional independent check of all native input IDs and all sampled pieces."""

from collections import Counter
import sys, json
from pathlib import Path
from tasks import MODELS, OUT, cases, INP, GEN
from receipts import replay
from fetch import get


def check(folder):
    import llama_cpp as lib

    d = replay()
    counts = {}
    for key in MODELS:
        net = lib.Llama(
            model_path=get(folder, key),
            n_ctx=256,
            n_batch=256,
            n_threads=1,
            verbose=False,
        )
        tok = lambda x: net.tokenize(x.encode(), special=True, add_bos=False)
        n = 0
        for (k, i, s), r in d.items():
            if k != key:
                continue
            seq = tok(r["left"]) + tok(" ") * r["pad"] + tok(r["right"])
            assert seq == r["input"] and len(seq) == INP
            assert r["eos"] == net.token_eos()
            decoded = net.detokenize(r["output"], special=True).decode(
                "utf-8", "replace"
            )
            assert decoded == r["raw"]
            assert r["pieces"] == [
                net.detokenize([u], special=True).hex() for u in r["output"]
            ]
            assert all(0 <= u < net.n_vocab() for u in r["input"] + r["output"])
            n += 1
        counts[key] = dict(
            n=n,
            input_ids=n * INP,
            generated_ids=n * GEN,
            model_sha256=MODELS[key][-1],
            vocab=net.n_vocab(),
            binding=lib.__version__,
        )
        net.close()
    (OUT / "token_check.json").write_text(json.dumps(counts, indent=2) + "\n")
    print(counts)


if __name__ == "__main__":
    check(sys.argv[1])
