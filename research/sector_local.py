"""Offline optional constrained-token control. Replay requires no transformer runtime."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from research.sector_forecast import cases, ROOT
from research.counterfactual import digest
from research.counterfactual_run import write_once
from research.statement_evaluation import read

WEIGHTS = "f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b"
GRID = [-6, -3, 0, 3, 6]


def generate(texts, alphabet, n, path):
    import torch
    import transformers as tf

    torch.set_num_threads(3)
    with (path / "model.safetensors").open("rb") as f:
        import hashlib

        if hashlib.file_digest(f, "sha256").hexdigest() != WEIGHTS:
            raise ValueError("weights differ")
    tok = tf.AutoTokenizer.from_pretrained(
        path, local_files_only=True, padding_side="left"
    )
    model = tf.AutoModelForCausalLM.from_pretrained(
        path, dtype=torch.bfloat16, local_files_only=True
    ).eval()
    ids = []
    for ch in alphabet:
        (token,) = tok.encode(ch, add_special_tokens=False)
        ids.append(token)
    keys = list(texts)
    outputs = {}
    with torch.inference_mode():
        for i in range(0, len(keys), 6):
            subset = keys[i : i + 6]
            template = [
                tok.apply_chat_template(
                    [{"role": "user", "content": texts[k]}],
                    tokenize=False,
                    add_generation_prompt=True,
                    enable_thinking=False,
                )
                for k in subset
            ]
            inputs = tok(
                template, padding=True, return_tensors="pt", add_special_tokens=False
            )
            gen = model.generate(
                **inputs,
                max_new_tokens=n,
                min_new_tokens=n,
                do_sample=False,
                top_p=None,
                top_k=None,
                temperature=None,
                prefix_allowed_tokens_fn=lambda batch_id, prev: ids,
                pad_token_id=tok.pad_token_id,
            )
            for k, tokens in zip(subset, gen[:, -n:].tolist(), strict=True):
                outputs[k] = dict(tokens=tokens, answer=tok.decode(tokens))
    return dict(
        transformers=tf.__version__,
        torch=str(torch.__version__),
        token_ids=ids,
        outputs=outputs,
    )


def run(folder, texts, alphabet, n, path=None):
    plan = dict(
        model="Qwen/Qwen3-0.6B",
        weights=WEIGHTS,
        code=sha256(Path(__file__).read_bytes()).hexdigest(),
        texts=texts,
        alphabet=alphabet,
        length=n,
    )
    file = folder / "local.json"
    if path and not file.exists():
        raw = generate(texts, alphabet, n, path)
        write_once(file, dict(plan=plan, raw=raw, seal=digest([plan, raw])))
    data = read(file)
    raw = data["raw"]
    if (
        data["plan"] != plan
        or data["seal"] != digest([plan, raw])
        or set(texts) != set(raw["outputs"])
    ):
        raise ValueError("wrong local control")
    table = dict(zip(raw["token_ids"], alphabet, strict=True))
    for v in raw["outputs"].values():
        if (
            len(v["tokens"]) != n
            or "".join(table[t] for t in v["tokens"]) != v["answer"]
        ):
            raise ValueError("invalid digits")
    return {k: v["answer"] for k, v in raw["outputs"].items()}


def numerical(q, path=None):
    x = cases(q)
    task = """Forecast the next quarter in USD millions. R revenue, C direct cost, O operating profit, E other net operating costs. p is last quarter one year ago, last is the latest quarter. prior is target quarter one year ago. anchor carries over latest YoY trends to prior. Choose deviations from anchor in percent of prior R to minimize absolute errors. Digit 0 means -6%, 1 means -3%, 2 means zero, 3 means +3%, 4 means +6%. Return three digits in R,C,O order. Example 222 is exactly anchor.\n"""
    digits = run(
        ROOT / f"q{q}",
        {k: task + json.dumps(v) for k, v in x.items()},
        "01234",
        3,
        path,
    )
    out = {}
    for k, d in digits.items():
        v = {
            f: x[k]["anchor"][f] + GRID[int(j)] * x[k]["prior"]["R"] / 100
            for f, j in zip("RCO", d, strict=True)
        }
        out[k] = dict(v, E=v["R"] - v["C"] - v["O"])
    return out


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("q", type=int)
    a.add_argument("--weights", type=Path)
    args = a.parse_args()
    numerical(args.q, args.weights)
