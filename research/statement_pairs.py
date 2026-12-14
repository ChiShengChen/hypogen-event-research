"""Exploratory second pass after observing sparse paired generation. Reuse the exact direct answers."""
from __future__ import annotations

import argparse
import hashlib
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from research import economic_eval as ev, statement_generation as gen, statement_study as study
from research.counterfactual_run import write_once

ARM = "paired"
PAIR = """把這題當成提出待驗的競爭解釋。你可以從同一句指引提出兩條有待驗證的條件假說，摘要沒有交代未來結果是正常的。
先拆開已知事實與假設。quote 只支持出發點，未知細節用「若」明示，絕不將條件寫成公司披露。
每個立場先找兩條能獨立成立的路徑，再逐條審查。只要有可說明的經濟依據就保留兩條，不得虛構數據。
先固定該立場的營收範圍。思考銷量×單價、產品組合、銷貨成本與固定成本吸收、費用。從不同科目反推兩條可能路徑。
若有毛利率基準 g，同樣的營收 R 下，銷貨成本小於 R×(1−g) 和大於它各可能怎麼發生？指明何以偏向某一側。
若只能看營業利益正負，問毛利是否覆蓋營業費用。缺乏足以推論跨越零的依據時，保留真實判斷，別硬湊反向概率。
先從公司摘要中有的產品或業務出發。每個機制須說明它與該事件的關係、會改變哪項收入或成本，不能只把數學不等式重述一遍。
觀望也要考慮兩個等揭露後才能分辨的經濟劇本。各寫清要等哪一筆、若出現哪個結果轉向何種判斷。
最後檢查同一立場兩個機制是否可以分開驗證，盡量選有辨別力的共同指標。有合理依據才讓預測分居門檻兩邊。
"""
PROMPT = gen.COMMON + PAIR


def run(original, out, workers, max_calls):
    if workers < 1 or max_calls < 0:
        raise ValueError("invalid budget")
    cases = study.inputs()
    earlier = ev.Store(original, max_calls=0)
    if study.design(cases) != earlier.read("plan.json"):
        raise ValueError("control evidence or plan changed")
    control = {c.id: study.request(earlier, c.id+"-direct", study.GENERATOR, gen.PROMPTS["direct"],
                                   c.packet(), gen.response_schema(c)) for c in cases}
    if any(earlier.read("predictions.json")[i]["direct"] != x for i, x in control.items()):
        raise ValueError("control predictions changed")
    rng = random.Random(study.SEED + "-paired")
    orders = {}
    for judge in study.JUDGES:
        indices = list(range(len(cases)))
        rng.shuffle(indices)
        for i, k in enumerate(indices):
            orders[f"{cases[k].id}-{judge}"] = ["direct", ARM] if i % 2 else [ARM, "direct"]
    spec = {"parent_plan": hashlib.sha256((original/"plan.json").read_bytes()).hexdigest(),
            "control_predictions": hashlib.sha256((original/"predictions.json").read_bytes()).hexdigest(),
            "script": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "prompt": PROMPT,
            "order": orders, "scope": "Exploratory same-sample comparison after inspecting path counts. "
            "Same inputs, model, schema, judge prompts and scoring as the first run. Use no realized values."}
    write_once(out / "plan.json", spec)
    store = ev.Store(out, max_calls=max_calls)

    def generate(c):
        return study.request(store, c.id+"-"+ARM, study.GENERATOR, PROMPT, c.packet(), gen.response_schema(c))

    def vote(job):
        c, j, flip = job
        k = f"{c.id}-{j}"
        a, b = orders[k][::-1 if flip else 1]
        packet = {"packet": c.packet(), "A": answers[c.id][a], "B": answers[c.id][b]}
        return study.request(store, f"{k}-{flip}", study.JUDGES[j], gen.JUDGE, packet, gen.VOTE)

    rng.shuffle(cases)
    with ThreadPoolExecutor(workers) as pool:
        answers = {c.id: {"direct": control[c.id], ARM: ans}
                   for c, ans in zip(cases, pool.map(generate, cases), strict=True)}
        write_once(out / "predictions.json", answers)
        print("All paired predictions sealed", flush=True)
        jobs = [(c, j, i) for c in cases for j in study.JUDGES for i in (0, 1)]
        rng.shuffle(jobs)
        for i, _ in enumerate(pool.map(vote, jobs), 1):
            if i % 12 == 0:
                print("vote",i,"/",len(jobs),flush=True)
    print("Verified all requests. New calls:", store.calls)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--original", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--max-calls", type=int, default=0)
    args = p.parse_args()
    run(args.original, args.out, args.workers, args.max_calls)
