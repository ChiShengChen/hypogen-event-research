"""CPU mixed precision greedy binary masks for the optional open-weight arm."""

import argparse
from pathlib import Path
import hashlib
from research.sector_sets import local_texts, DIR, digest, write_once
from research.sector_local import WEIGHTS, read


def decode(texts, path):
    import torch
    import transformers as tf

    torch.set_num_threads(4)
    with (path / "model.safetensors").open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != WEIGHTS:
            raise ValueError("wrong weights")
    tok = tf.AutoTokenizer.from_pretrained(
        path, local_files_only=True, padding_side="left"
    )
    model = tf.AutoModelForCausalLM.from_pretrained(
        path, dtype=torch.bfloat16, local_files_only=True
    ).eval()
    # Keep bfloat16 weights resident. On CPUs without native BF16 arithmetic,
    # promote only one linear layer at a time. Reuse the original output dtype.
    import types

    def project(layer, x):
        bias = None if layer.bias is None else layer.bias.float()
        return torch.nn.functional.linear(x.float(), layer.weight.float(), bias).to(
            x.dtype
        )

    for layer in model.modules():
        if isinstance(layer, torch.nn.Linear):
            layer.forward = types.MethodType(project, layer)
    ids = []
    for digit in "01":
        (token,) = tok.encode(digit, add_special_tokens=False)
        ids.append(token)
    outputs = {}
    with torch.inference_mode():
        for lo in range(0, len(texts), 4):
            keys = list(texts)[lo : lo + 4]
            t = [
                tok.apply_chat_template(
                    [dict(role="user", content=texts[k])],
                    tokenize=False,
                    add_generation_prompt=True,
                    enable_thinking=False,
                )
                for k in keys
            ]
            inputs = tok(t, add_special_tokens=False, padding=True, return_tensors="pt")
            seq = model.generate(
                **inputs,
                max_new_tokens=6,
                min_new_tokens=6,
                do_sample=False,
                temperature=None,
                top_k=None,
                top_p=None,
                prefix_allowed_tokens_fn=lambda batch_id, prev: ids,
                pad_token_id=tok.pad_token_id
            )
            for k, tokens in zip(keys, seq[:, -6:].tolist(), strict=True):
                outputs[k] = dict(tokens=tokens, answer=tok.decode(tokens))
            print(len(outputs), flush=True)
    return dict(
        outputs=outputs,
        ids=ids,
        torch=str(torch.__version__),
        transformers=tf.__version__,
    )


def masks(path=None):
    texts = local_texts()
    plan = dict(
        texts=texts,
        weights=WEIGHTS,
        model="Qwen/Qwen3-0.6B",
        code=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    )
    file = DIR / "local.json"
    if path and not file.exists():
        raw = decode(texts, path)
        write_once(file, dict(plan=plan, raw=raw, seal=digest([plan, raw])))
    data = read(file)
    raw = data["raw"]
    if (
        data["plan"] != plan
        or data["seal"] != digest([plan, raw])
        or set(texts) != set(raw["outputs"])
    ):
        raise ValueError("different local input")
    table = dict(zip(raw["ids"], "01", strict=True))
    for v in raw["outputs"].values():
        if (
            len(v["tokens"]) != 6
            or "".join(table[j] for j in v["tokens"]) != v["answer"]
        ):
            raise ValueError("bad mask")
    return {key: v["answer"] for key, v in raw["outputs"].items()}


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--weights", type=Path)
    masks(a.parse_args().weights)
