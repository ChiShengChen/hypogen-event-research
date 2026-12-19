"""Freeze a blind draw, issue disjoint views, and verify every scoring input."""

import json
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from random import Random

from research.hypogen2.p4.design import compact, digest, read, require, write
from research_app import mechanism_compiler as compiler

from .families import BOOK, SYMBOLS, instantiate, settlement_form
from .probes import probe

HERE = Path(__file__).resolve().parent
PROMPT = (
    compiler.PROMPT
    + """
請計算事件描述的單期結算金額，主指標單位為元，兩期相減由系統處理。明細欄以原文代號為準，label 和 quote 均取原欄名，kind 為 row。不額外引入常數或輸入。沒有連動限制。請自行決定算式、對照和兩種機制。"""
)
RANK = """依各事件的生效條款，選能重現單期結算金額的算式。只依題面，不能補寫選項。POS 取正部，GT(X,Y,Z) 在 X>Y 時取 Z 否則取零，GE 含等號，SUM 為逐列加總，PEAK 取跨列最大。回傳 id 和所選 K 代號的對照，無合適者用 null。"""
AFTER = (
    RANK
    + """下面的試算是電腦任選的合成明細及各選項的輸出，沒有給定正確計價結果。請重新核對原文並獨立判斷。"""
)
SEALED = ("PROTOCOL.md", "families.py", "design.py", "probes.py", "score.py")


def problems(seed):
    """One production proposal plus a matched pair of ranking cases per family.

    Flip one clause within each ranking pair. Pick the proposal from the other
    two variants. The random order, column mapping and menu are independent.
    """
    rng = Random(seed)
    generated, ranked = [], []
    for family in range(len(BOOK)):
        index = rng.randrange(4)
        other = index ^ rng.choice([1, 2])
        unseen = rng.choice([x for x in range(4) if x not in (index, other)])
        for role, variant in (
            ("open", unseen),
            ("diagnostic", index),
            ("control", other),
        ):
            perm = "".join(rng.sample(SYMBOLS, 4))
            flags = divmod(variant, 2)
            event, fields, variants = instantiate(family, flags, perm)
            key = {
                "family": family,
                "flags": list(flags),
                "permutation": perm,
                "role": role,
            }
            if role == "open":
                generated.append((event, key))
            else:
                rng.shuffle(variants)
                menu = {
                    f"K{k}": settlement_form(f, fields)
                    for k, f in enumerate(variants, 1)
                }
                ranked.append(({**event, "options": menu}, key | {"fields": fields}))
    rng.shuffle(generated)
    rng.shuffle(ranked)
    return {
        **{f"E{idx:02}": pair for idx, pair in enumerate(generated, 1)},
        **{f"R{idx:02}": pair for idx, pair in enumerate(ranked, 1)},
    }


@lru_cache(maxsize=96)
def _sample(spec):
    fields, options = json.loads(spec)
    return probe(fields, "元", options)


def sample(view, key):
    return _sample(compact([key["fields"], view["options"]]))


def forms(draw, phase):
    if phase not in ("open", "rank", "recheck"):
        raise ValueError("unknown phase")
    out = []
    for code, (view, key) in draw.items():
        if (phase == "open") != code.startswith("E"):
            continue
        row = {"id": code, **view}
        if phase == "recheck":
            row["example"] = sample(view, key)[key["role"]]
        out.append(row)
    return {
        "instruction": {"open": PROMPT, "rank": RANK, "recheck": AFTER}[phase],
        "items": out,
    }


def stamp(path):
    return sha256(path.read_bytes()).hexdigest()


def manifest(seed):
    draw = problems(seed)
    return {
        "version": 1,
        "source": {file: stamp(HERE / file) for file in SEALED},
        "answer_key": digest(draw),
        "forms": {
            phase: digest(forms(draw, phase)) for phase in ("open", "rank", "recheck")
        },
    }


def verify():
    seed = read(HERE / "draw.json")["seed"]
    require(manifest(seed) == read(HERE / "design_lock.json"), "design lock changed")
    return problems(seed)


def freeze(tmp):
    import secrets

    seed = secrets.token_hex(24)
    tmp.mkdir(parents=True, exist_ok=False)
    draw = problems(seed)
    write(tmp / "draw.json", {"seed": seed})
    for phase in ("open", "rank", "recheck"):
        write(tmp / (phase + ".json"), forms(draw, phase))
    write(HERE / "design_lock.json", manifest(seed))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path)
    parser.add_argument("--show", choices=["open", "rank", "recheck"])
    opts = parser.parse_args()
    if opts.freeze:
        freeze(opts.freeze)
    elif opts.show:
        print(json.dumps(forms(verify(), opts.show), ensure_ascii=False, indent=2))
    else:
        print(len(verify()), "cases verified")
