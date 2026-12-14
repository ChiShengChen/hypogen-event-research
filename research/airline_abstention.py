"""Exploratory rounded-load retest after full-information saturation. No changes to the original runs."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from random import Random
import argparse

from research import (
    airline_twins as tw,
    airline_precision as precision,
    airline_generation as g,
)
from research import economic_eval as ev
from research.counterfactual import digest
from research.counterfactual_run import write_once
from research.statement_study import request

ROOT = tw.ROOT / "rounded"
TASK = """匿名航空財報，8 題獨立。唯一有捨入誤差的數字為 current.load_pct，顯示整數代表真值可為該數正負 0.5 個百分點內任意實數，含兩端。沒有其他隱含條件。base 是基期，當期只揭露 total 合併營收、cost 營業費用、op 營業利益和捨入後的載客率。兩因子皆正。其他收入 other 固定。載客率 load_pct=100×旅客里程/座位里程。客運收入＝客運收益×旅客里程/100＝total−other。cost＝單位費用×座位里程/100。
revenue 題只有 first 客運收益、second 旅客里程變化，固定座位里程和單位費用。cost 題只有 first 單位費用、second 座位里程變化，固定旅客里程與客運收益。使用中點分解，單項貢獻金額等於自身變化乘另一因子兩期平均再除以100。
若所有可行真值中絕對貢獻較大的一項均為 first 或均為 second，才填該項。若兩種主因皆有可能、或包含平手，必須填 unknown。只給選項。"""
PROMPTS = {
    "direct": TASK + "請直接依題判斷。",
    "boundary": TASK
    + """
設 g 為當期對基期的該乘積倍數，收入題記得扣掉 other。算出兩項絕對貢獻相等時的當期載客率，收入題用基期載客率乘 √g，費用題則除以 √g。若臨界值落在捨入區間內，填 unknown。否則收入題的 second 倍數為載客率新舊比，費用題為舊新比。若 g>1，倍數較大者主導，若 g<1，倍數較小者主導。""",
}
SCHEMA = ev._object(
    **{
        f"Q{i}": {"type": "string", "enum": ["first", "second", "unknown"]}
        for i in range(8)
    }
)


def packet(row):
    p = deepcopy(row["data"])
    p["current"]["load_pct"] = precision.interval(p["current"]["load_pct"], 1.0)[0]
    return p


def run(limit=0, workers=1):
    batches = tw.build()
    packets = [{f"Q{j}": packet(v) for j, v in enumerate(b)} for b in batches]
    design = dict(
        model=g.MODEL,
        prompts=PROMPTS,
        suffix=ev.SUFFIX,
        schema=SCHEMA,
        packets=packets,
        code={
            p.name: sha256(p.read_bytes()).hexdigest()
            for p in (Path(__file__), Path(precision.__file__), Path(tw.__file__))
        },
        protocol=(ROOT / "protocol.md").read_text(),
        worlds=digest(batches),
    )
    write_once(ROOT / "design.json", design)
    store = ev.Store(ROOT, max_calls=limit)
    jobs = [(i, m) for i in range(8) for m in PROMPTS]
    Random(931823).shuffle(jobs)

    def one(job):
        i, m = job
        k = f"rounded{i}-{m}"
        ans = request(store, k, g.MODEL, PROMPTS[m], packets[i], SCHEMA)
        print(k, flush=True)
        return k, ans

    with ThreadPoolExecutor(max_workers=workers) as pool:
        responses = dict(pool.map(one, jobs))
    write_once(
        ROOT / "seal.json", dict(design=digest(design), answers=digest(responses))
    )
    return batches, responses


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-calls", type=int, default=0)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    run(args.max_calls, args.workers)
