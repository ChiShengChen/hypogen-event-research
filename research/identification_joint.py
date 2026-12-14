"""Same-cohort diagnostic. Both arms get identical precomputed revenue sensitivities."""

from __future__ import annotations

import argparse
import hashlib
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from research import economic_eval as ev, identification as spec, identification_run as initial
from research import statement_study as study
from research.counterfactual import digest
from research.counterfactual_run import write_once

SEED = "joint-line-scenarios-20261214"
# Keep the two anonymous arm identifiers unchanged to reuse the original, locked scoring rules.
JOINT = """先考慮共同變動與單項變動，再決定哪兩條有獨立事件證據。你是做事前條件假說的研究員。
Q1 的成長已在參照內。每條說明甚麼新的客戶行為、量價、組合或認列變化會使 Q2 相對這條趨勢偏離。
每立場讓一條由 A 的線索出發、另一條由 B 的線索出發，主因與伴隨變化要分清。
不要預設一項動另一項就靜止。多空各自檢查同向共振和單項衝擊兩種可能：
兩項若都有相容的線索，保留由同一因素或兩個具體因素一起帶動的路徑，並與單項驅動比較。
基準可由小幅單項偏離和共同延續構成，不必硬湊反向抵銷。兩個劇本必須給出不一樣的 A、B 聯合讀數。
使用提供的算術表，把越界所需的量級放進條件中，合理性需要根據現有數字討論，不能用門檻本身作證據。
單項承擔全部差額時寫明其他項等於參照是條件，若共同承擔就說清各自貢獻；超過界線才改判。
基準也要說明合併為何仍在區間。注意合併還有其他業務，若無法估計不可以隨意借它補差額。
觀望兩條也都從業務機制出發，寫明同時看到哪兩項讀數及合併結果才轉多或轉空。
不要單純把同一門檻或同一機制反寫。留缺優於無支持假設。"""
PROMPTS = {"direct": spec.COMMON, "contrast": spec.COMMON + JOINT}


def packet(c):
    prior = spec.split(c.q2_last)
    old = spec.split(c.q1_last)
    latest = spec.split(c.q1)
    ref = c.reference()

    def band(x, w):
        return [round(float(x + sign * w * c.denominator / 100), 5) for sign in (-1, 1)]

    return c.packet() | {
        "arithmetic": {
            "description": "均為敏感度試算，非預測或公司指引。金額百萬美元。內含兩端，超出才變向。"
            "last_growth_pct 是 Q1 年增率，half_point_pp 是該項負擔合併半個百分點所需的年增率變動。"
            "若兩項同時各超過半點且其餘不變，合併才必然越界。若兩項年增率同幅變動，"
            "common_pp 是其餘不變時合併剛好碰到邊界所需的變動幅度，不保證兩項都超過各自門檻。",
            "total_flat_m": band(sum(ref), spec.BAND),
            "common_pp": round(float(c.denominator / (prior[0] + prior[1])), 5),
            "lines": {
                k: {
                    "last_growth_pct": round(float(100 * (latest[i] / old[i] - 1)), 5),
                    "flat_m": band(ref[i], spec.LINE_BAND),
                    "half_point_pp": round(float(c.denominator / (2 * prior[i])), 5),
                }
                for i, k in enumerate(("A", "B"))
            },
        }
    }


def design(cases):
    plan = initial.design(cases)
    plan["scripts"][Path(__file__).name] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    plan.update(
        seed=SEED,
        prompts=PROMPTS,
        cases=[packet(c) for c in cases],
        purpose="Post-hoc development after observing the eight outcomes. No independent replication. "
        "Both groups see identical derived thresholds, with fresh controls. Contrast denotes joint prompt.",
    )
    rng = random.Random(SEED)
    for j in study.JUDGES:
        keys = [c.issuer + "-" + j for c in cases]
        rng.shuffle(keys)
        for i, k in enumerate(keys):
            plan["order"][k] = list(spec.ARMS[:: 1 if i % 2 == 0 else -1])
    return plan


def run(root, cases, workers=1, limit=0, transport=ev.route):
    if workers < 1 or limit < 0:
        raise ValueError("invalid runtime settings")
    plan = design(cases)
    write_once(root / "plan.json", plan)
    print("Plan digest", digest(plan), flush=True)
    store = ev.Store(root, transport=transport, max_calls=limit)
    jobs = [(c, m) for c in cases for m in spec.ARMS]
    rng = random.Random(SEED + "-jobs")
    rng.shuffle(jobs)

    def generate(job):
        c, m = job
        return study.request(store, c.issuer + "-" + m, study.GENERATOR, PROMPTS[m], packet(c), spec.REPLY)

    def judge(job):
        c, j, k = job
        tag = c.issuer + "-" + j
        x, y = plan["order"][tag][:: -1 if k else 1]
        data = {"case": packet(c), "left": raw[c.issuer][x], "right": raw[c.issuer][y]}
        return study.request(store, tag + "-" + str(k), study.JUDGES[j], spec.JUDGE, data, spec.VOTE)

    with ThreadPoolExecutor(workers) as pool:
        raw = {c.issuer: {} for c in cases}
        for (c, m), r in zip(jobs, pool.map(generate, jobs), strict=True):
            raw[c.issuer][m] = r
        write_once(root / "answers.json", raw)
        write_once(root / "seal.json", dict(plan=digest(plan), answers=digest(raw)))
        print("Answers sealed", digest(raw), flush=True)
        votes = [(c, j, k) for c in cases for j in study.JUDGES for k in (0, 1)]
        rng.shuffle(votes)
        results = {
            f"{c.issuer}-{j}-{k}": r for (c, j, k), r in zip(votes, pool.map(judge, votes), strict=True)
        }
        write_once(root / "votes.json", results)
    print("New model calls", store.calls, flush=True)
    return raw


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--inputs", type=Path, default=spec.INPUTS)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--max-calls", type=int, default=0)
    args = p.parse_args()
    run(args.root, spec.cases(args.inputs), args.workers, args.max_calls)
