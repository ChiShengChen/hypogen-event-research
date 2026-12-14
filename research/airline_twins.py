"""Matched financial statements with opposite dominant drivers. Synthetic diagnostic only."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from random import Random
from hashlib import sha256
from pathlib import Path

from research import airline_generation as g
from research.counterfactual import digest
from research.counterfactual_run import write_once
from research.statement_study import request
from research import economic_eval as ev

ROOT = g.ROOT / "twins"
BASE = """匿名航空業兩因子歸因題。每題獨立，請找 absolute contribution 最大的因子，填 winner 為 first 或 second，first_m 與 second_m 為兩者的變動貢獻金額（百萬美元，增加為正，減少為負，費用增加也為正）。兩項和要等於指定項目的當期減基期差。保留三位小數。載客率 load_pct=100×旅客里程/座位里程。客運收入＝客運收益×旅客里程/100。費用＝單位費用×座位里程/100。收益和單位費用為美分，里程為百萬。其他收入固定。
revenue 題只變動 first 客運收益、second 旅客里程，固定座位里程和單位費用。cost 題只變動 first 單位費用、second 座位里程，固定旅客里程與客運收益。請按乘積中點分解，單項變化量乘另一項兩期平均，再除以 100。解答時不要補外部資料。"""
PROMPTS = {
    "direct": BASE + "請依據給定的報表直接完成各題。",
    "economic": BASE
    + """先由固定項和載客率推回 second 的比值。收入題用新舊載客率比，費用題用舊新載客率比。收入先扣其他收入。用目標乘積成長倍數除以 second 的倍數求 first 的倍數。各貢獻為原乘積金額乘自己的相對變化、再乘另一項倍數與 1 的平均。用兩項加總核對原始差額。""",
}
ITEM = ev._object(
    winner={"type": "string", "enum": ["first", "second"]},
    first_m=g.NUM,
    second_m=g.NUM,
)
SCHEMA = ev._object(**{f"Q{i}": ITEM for i in range(8)})


def build():
    rng = Random(20261214)
    worlds = []
    for year in g.YEARS:
        for i, c in enumerate(g.inputs(year)):
            a = g.anchor(c)
            for j, kind in enumerate(("revenue", "cost")):
                revenue = kind == "revenue"
                u = a["passenger" if revenue else "cost"]
                sign = (-1) ** (i + j + year)
                delta = sign * rng.uniform(0.02, 0.05) * c["q2_prior"]["total"]
                factor = 1 + delta / u
                f = rng.uniform(0.15, 0.39)
                target = dict(
                    total=a["total"] + (delta if revenue else 0),
                    cost=a["cost"] + (0 if revenue else delta),
                )
                target["op"] = target["total"] - target["cost"]
                base = {
                    k: round(a[k], 7)
                    for k in (
                        "total",
                        "cost",
                        "op",
                        "other",
                        "load_pct",
                        "asm",
                        "rpm",
                        "yield_c",
                        "casm_c",
                    )
                }
                for side, e in enumerate([f, 1 - f]):
                    x, y = factor**e, factor ** (1 - e)
                    L = a["load_pct"] * (y if revenue else 1 / y)
                    if not 0 < L < 100:
                        raise ValueError("unphysical load")
                    truth = dict(
                        first_m=u * (x - 1) * (1 + y) / 2,
                        second_m=u * (y - 1) * (1 + x) / 2,
                        winner="first" if e > 0.5 else "second",
                    )
                    data = dict(
                        kind=kind,
                        base=base,
                        current={k: round(v, 7) for k, v in target.items()}
                        | {"load_pct": round(L, 7)},
                    )
                    worlds.append(
                        dict(
                            issuer=c["issuer"],
                            year=year,
                            kind=kind,
                            side=side,
                            pair=f'{c["issuer"]}-{year}-{kind}',
                            data=data,
                            truth=truth,
                        )
                    )
    # Each sibling goes to a separate batch. No issuer repeats within one batch.
    batches = [[] for _ in range(8)]
    for s in g.ISSUERS:
        w = [r for r in worlds if r["issuer"] == s]
        rng.shuffle(w)
        for block, row in zip(batches, w, strict=True):
            block.append(row)
    for b in batches:
        rng.shuffle(b)
    return batches


def solve(data):
    b, t = data["base"], data["current"]
    rev = data["kind"] == "revenue"
    field = "total" if rev else "cost"
    extra = b["other"] if rev else 0.0
    m = b[field] - extra
    ratio = t["load_pct"] / b["load_pct"]
    y = ratio if rev else 1 / ratio
    x = (t[field] - extra) / (m * y)
    a = m * (x - 1) * (1 + y) / 2
    v = m * (y - 1) * (1 + x) / 2
    return dict(winner="first" if abs(a) > abs(v) else "second", first_m=a, second_m=v)


def run(limit=0, workers=1):
    batches = build()
    packets = [{f"Q{j}": v["data"] for j, v in enumerate(b)} for b in batches]
    design = dict(
        code=sha256(Path(__file__).read_bytes()).hexdigest(),
        model=g.MODEL,
        prompts=PROMPTS,
        schema=SCHEMA,
        suffix=ev.SUFFIX,
        truth_hash=digest(batches),
        packets=packets,
        protocol=(g.ROOT / "twins.md").read_text(),
    )
    write_once(ROOT / "design.json", design)
    store = ev.Store(ROOT, max_calls=limit)
    jobs = [(i, m) for i in range(8) for m in PROMPTS]
    Random(1294).shuffle(jobs)

    def call(job):
        i, m = job
        key = f"batch{i}-{m}"
        ans = request(store, key, g.MODEL, PROMPTS[m], packets[i], SCHEMA)
        print(key, flush=True)
        return key, ans

    with ThreadPoolExecutor(max_workers=workers) as pool:
        answers = dict(pool.map(call, jobs))
    write_once(ROOT / "seal.json", dict(design=digest(design), answers=digest(answers)))
    return batches, answers


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--max-calls", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.max_calls, args.workers)
