"""Fixed token generation with a shared-prefix trie and isolated sequence IDs."""

import time, sys, json, os
import numpy as np
import llama_cpp as lib
from llama_cpp._internals import LlamaContext
from tasks import MODELS, INP, GEN, SLOTS, LOGS, cases, seed, prompt
from fetch import get
from decode_text import unpack

BLOCK = 4
MAXSEQ = BLOCK * 8
CHUNK = 512


class Engine:
    def __init__(self, path):
        self.net = lib.Llama(
            model_path=path,
            n_ctx=256,
            n_batch=256,
            n_threads=7,
            n_threads_batch=7,
            verbose=False,
        )
        params = self.net.context_params
        params.n_ctx = MAXSEQ * 256
        params.n_batch = CHUNK
        params.n_ubatch = CHUNK
        params.n_seq_max = MAXSEQ
        params.kv_unified = True
        self.ctx = LlamaContext(model=self.net._model, params=params, verbose=False)
        self.b = lib.llama_batch_init(CHUNK, 0, MAXSEQ)
        self.vocab = self.net.n_vocab()
        self.end = self.net.token_eos()
        assert len(self.tok(" ")) == 1

    def close(self):
        lib.llama_batch_free(self.b)
        self.ctx.close()
        self.net.close()

    def tok(self, s):
        return self.net.tokenize(s.encode("utf-8"), special=True, add_bos=False)

    def package(self, key, t, slot, draft):
        a, b = prompt(t, slot, draft)
        x, y = self.tok(a), self.tok(b)
        pad = INP - len(x) - len(y)
        if pad < 0:
            raise ValueError((key, t["idx"], slot, "prompt overflow", -pad))
        ids = x + self.tok(" ") * pad + y
        return dict(
            model=key,
            task=t["idx"],
            slot=slot,
            seed=seed(key, t["idx"], slot),
            left=a,
            right=b,
            pad=pad,
            input=ids,
        )

    def forward(self, rows, n):
        # rows contain a single token and exactly those sequences sharing that prefix
        pred = np.empty((n, self.vocab), np.float32)
        seen = set()
        b = self.b
        for start in range(0, len(rows), CHUNK):
            chunk = rows[start : start + CHUNK]
            b.n_tokens = len(chunk)
            get_logits = []
            for k, (pos, tok, seqs, last) in enumerate(chunk):
                b.pos[k] = pos
                b.token[k] = tok
                b.n_seq_id[k] = len(seqs)
                for j, seq in enumerate(seqs):
                    b.seq_id[k][j] = seq
                b.logits[k] = int(last)
                if last:
                    get_logits.append(seqs)
            code = lib.llama_decode(self.ctx.ctx, b)
            if code:
                raise RuntimeError(("llama_decode", code))
            if get_logits:
                a = np.ctypeslib.as_array(
                    lib.llama_get_logits(self.ctx.ctx),
                    shape=(len(get_logits), self.vocab),
                )
                for j, seqs in enumerate(get_logits):
                    pred[seqs] = a[j]
                    seen.update(seqs)
        assert seen == set(range(n))
        return pred

    def prefill(self, ids):
        lib.llama_memory_clear(self.ctx.memory, True)
        n = len(ids)
        rows = []

        def expand(group, pos):
            children = {}
            for i in group:
                children.setdefault(ids[i][pos], []).append(i)
            for tok, sub in children.items():
                rows.append((pos, tok, sub, pos == INP - 1))
                if pos != INP - 1:
                    expand(sub, pos + 1)

        expand(range(n), 0)
        return self.forward(rows, n)

    def complete(self, items):
        n = len(items)
        assert n <= MAXSEQ
        seeds = [np.random.default_rng(r["seed"]) for r in items]
        logits = self.prefill([r["input"] for r in items])
        for item in items:
            item["output"] = []
        for k in range(GEN):
            # Always draw all slots, even when the first line has terminated.
            ids = np.argpartition(-logits, 32, axis=1)[:, :32]
            ids = np.sort(ids, axis=1)
            v = np.take_along_axis(logits, ids, axis=1).astype(np.float64)
            p = np.exp((v - v.max(1, keepdims=True)) / 0.65)
            p /= p.sum(1, keepdims=True)
            tokens = [int(r.choice(idx, p=prob)) for r, idx, prob in zip(seeds, ids, p)]
            for item, tok in zip(items, tokens):
                item["output"].append(tok)
            if k != GEN - 1:
                logits = self.forward(
                    [(INP + k, tok, [j], True) for j, tok in enumerate(tokens)], n
                )
        for item in items:
            pieces = [
                self.net.detokenize([tok], special=True).hex() for tok in item["output"]
            ]
            item["pieces"] = pieces
            item["eos"] = self.end
            item.update(unpack(item))
        return items


def run(folder, key):
    path = get(folder, key)
    engine = Engine(path)
    # Control CPU contention without changing any decoding parameters.
    threads = int(os.environ.get("V3_THREADS", "4"))
    lib.llama_set_n_threads(engine.ctx.ctx, threads, threads)
    LOGS.mkdir(exist_ok=True)
    start = time.monotonic()
    try:
        for offset in range(0, len(cases()), BLOCK):
            tasks = cases()[offset : offset + BLOCK]
            for stage, slots in enumerate([SLOTS[:3], SLOTS[3:]]):
                file = LOGS / f"{key}_{offset:02d}_{stage}.json"
                if file.exists():
                    rows = json.loads(file.read_text())
                else:
                    items = [
                        engine.package(
                            key, t, s, None if not stage else drafts[t["idx"]]
                        )
                        for t in tasks
                        for s in slots
                    ]
                    rows = engine.complete(items)
                    temp = file.with_suffix(".partial")
                    temp.write_text(json.dumps(rows, separators=(",", ":")) + "\n")
                    temp.rename(file)
                if not stage:
                    drafts = {r["task"]: r["answer"] for r in rows if r["slot"] == "D"}
                print(
                    key,
                    offset,
                    stage,
                    len(rows),
                    round(time.monotonic() - start, 1),
                    flush=True,
                )
    finally:
        engine.close()


if __name__ == "__main__":
    for key in sys.argv[2:] or MODELS:
        run(sys.argv[1], key)
