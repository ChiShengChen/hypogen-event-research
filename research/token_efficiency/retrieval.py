"""Matched closed-set evidence lookup. No network calls or generated reasoning."""

import argparse
import hashlib
import json
from math import isfinite
from pathlib import Path

from research.objective_feedback.v4.tasks import MODELS
from research_app.research import build_context
from research_app.schema import Event
from research_app.token_efficiency import serialize, V2

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE.parents[1] / "research_app" / "examples"
FILES = [EXAMPLES / (name + ".json") for name in ("asml-earnings", "asml-q3", "intel-high-na", "nvidia-h20")]
PROFILES = ("off", "compact-v1", V2)


def documents():
    for file in FILES:
        report = build_context(Event.model_validate_json(file.read_bytes()))
        evidence = [dict(row, label=i) for i, row in enumerate(report["evidence"])]
        assert 2 <= len(evidence) <= 10
        yield file.stem, evidence


def prefix(model, data):
    task = "Find the paragraph containing the exact excerpt. Answer with its label digit only.\n"
    if model == "llama":
        return "<|begin_of_text|><|start_header_id|>user<|end_header_id|>\n\n" + task + data
    return "<|im_start|>user\n" + task + data


def suffix(model, excerpt):
    question = "\nExcerpt: " + excerpt + "\nLabel?"
    if model == "llama":
        return question + "<|eot_id|><|start_header_id|>assistant<|end_header_id|>\n\n"
    return question + "<|im_end|>\n<|im_start|>assistant\n"


def evaluate(net, key):
    from llama_cpp import llama_get_logits_ith

    def tokens(text):
        return net.tokenize(text.encode(), special=True, add_bos=False)

    for case, rows in documents():
        labels = [tokens(str(i)) for i in range(len(rows))]
        assert all(len(label) == 1 for label in labels)
        for profile in PROFILES:
            identity = {} if profile == "off" else {"token_efficiency": profile}
            text = serialize({"evidence": rows}, identity)
            shared = tokens(prefix(key, text))
            net.reset()
            net.eval(shared)
            for i, row in enumerate(rows):
                start = (len(row["quote"]) - 24) // 2
                excerpt = row["quote"][start:start + 24]
                assert sum(excerpt in item["quote"] for item in rows) == 1
                tail = tokens(suffix(key, excerpt))
                assert len(shared) + len(tail) <= net.n_ctx()
                # llama-cpp-python 0.3.38 removes the suffix from KV on the next eval.
                net.n_tokens = len(shared)
                net.eval(tail)
                logits = llama_get_logits_ith(net._ctx.ctx, -1)
                scores = [float(logits[label]) for label, in labels]
                assert all(isfinite(score) for score in scores)
                yield dict(case=case, profile=profile, gold=i, scores=scores,
                           prefix=len(shared), tail=len(tail), excerpt=excerpt)


def run(weights, key, output):
    from llama_cpp import Llama

    file = weights / f"{key}.gguf"
    with file.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == MODELS[key][-1]
    net = Llama(model_path=str(file), n_ctx=4096, n_batch=512,
                n_threads=4, n_threads_batch=4, verbose=False)
    try:
        with output.open("x") as stream:
            for row in evaluate(net, key):
                print(json.dumps(row, ensure_ascii=False, allow_nan=False), file=stream, flush=True)
    finally:
        net.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.weights, args.model, args.output)
