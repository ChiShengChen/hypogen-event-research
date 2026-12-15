"""Replay the V2 excerpt probe on unique reduced panels, preserving original digit labels."""

import argparse
import hashlib
import json
from pathlib import Path

from research.token_efficiency.retrieval import FILES, MODELS, documents, prefix, suffix
from research_app.competing import STANCE_LABELS
from research_app.research import build_context
from research_app.schema import Event
from research_app.stance_evidence import select
from research_app.token_efficiency import V3, serialize

HERE = Path(__file__).resolve().parent


def panels():
    for path in FILES:
        report = build_context(Event.model_validate_json(path.read_bytes()))
        packet = {k: report[k] for k in ("event_text", "as_of", "target", "horizon", "evidence")}
        groups = {}
        for side in STANCE_LABELS:
            _, audit = select(packet, side)
            labels = tuple(i for i, row in enumerate(packet["evidence"]) if row["id"] in audit["included"])
            groups.setdefault(labels, []).append(side)
        for labels, sides in groups.items():
            yield path.stem, labels, sides


def run(weights, model, output):
    from llama_cpp import Llama, llama_get_logits_ith

    file = weights / f"{model}.gguf"
    with file.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == MODELS[model][-1]
    net = Llama(model_path=str(file), n_ctx=4096, n_batch=512,
                n_threads=4, n_threads_batch=4, verbose=False)

    def tokens(text):
        return net.tokenize(text.encode(), special=True, add_bos=False)

    cases = dict(documents())
    try:
        with output.open("x") as stream:
            for case, labels, sides in panels():
                rows = cases[case]
                if len(labels) == len(rows):
                    continue
                data = serialize({"evidence": [rows[i] for i in labels]}, {"token_efficiency": V3})
                shared = tokens(prefix(model, data))
                net.reset()
                net.eval(shared)
                for i in labels:
                    quote = rows[i]["quote"]
                    start = (len(quote) - 24) // 2
                    tail = tokens(suffix(model, quote[start:start + 24]))
                    net.n_tokens = len(shared)
                    net.eval(tail)
                    logits = llama_get_logits_ith(net._ctx.ctx, -1)
                    scores = []
                    for label in labels:
                        token, = tokens(str(label))
                        scores.append(float(logits[token]))
                    record = dict(case=case, labels=labels, sides=sides, gold=i, scores=scores,
                                  prefix=len(shared), tail=len(tail))
                    print(json.dumps(record, allow_nan=False), file=stream, flush=True)
    finally:
        net.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.weights, args.model, args.output)
