"""Freeze anonymous two-scenario forecasts. No target filings are read here."""

import argparse
import math
import random
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from pathlib import Path

from scipy.special import log_ndtr, ndtr, expit

from research import economic_eval as ev
from research.counterfactual import digest
from research.counterfactual_run import write_once
from research.statement_evaluation import read
from research.statement_study import request

ROOT = Path("docs/experiments/price-volume-profit")
MODEL = ev.MODELS["Astra"]
ISSUERS = ("AAL", "DAL", "UAL", "LUV", "JBLU", "ALK", "ULCC", "ALGT")
YEARS = (2024, 2025)
DRIVERS = ("yield_c", "asm", "load_pct", "other", "casm_c")
NUM = {"type": "number"}
TEXT = {"type": "string"}
PATH = ev._object(
    **{k: NUM for k in (*DRIVERS, "total", "op")}, mechanism=TEXT, falsifier=TEXT
)
SCHEMA = ev._object(first=PATH, rival=PATH)
TASK = """預測一家美國航空公司本年度第二季的實際營運數字。僅使用匿名資料，不猜公司或年份。輸出首選 first 和不同機制的競爭假說 rival，兩者都要填具體點估計。首選是你最可能的無條件預測。請勿用事後資訊，不要硬湊多空。
金額為百萬美元，里程為百萬英里。passenger 客運收入，total 合併營收，cost 合併營業費用，op 營業利益可為負，fuel 燃油，special 是報表獨立列示特殊營業費用，null 表示未獨立列出。rpm 收益旅客英里，asm 可售座位英里。yield_c 客運每旅客英里收益（美分，含組合效應），load_pct 載客率（0到100），other 非客運營收，casm_c 每可售座位英里合併費用（美分）。rpm=asm×load_pct/100，total=yield_c×rpm/100+other，op=total−casm_c×asm/100。可能有非航空收入或費用。
anchor 為上年第二季分項延續第一季同比變化後的參照。輸出絕對水準，非成長率。首選營收與營業利益都要預測其相對 anchor 的方向和金額。方向由金額自動判定，與參照差在上年第二季營收的正負 1% 內算平。營收及營業利益的金額容許誤差為上年第二季營收的 3%、2%。兩者都要準確。
每個 mechanism 用一到兩句繁體中文提出可檢驗的經濟機制，falsifier 給出一項能用當季財報或營運統計直接推翻機制的數值條件。請勿虛構已知事件。"""
PROMPTS = {
    "direct": TASK + "請依你的最佳判斷直接預測，並附上各分項。",
    "economic": TASK
    + """先比較上年季節性和本年第一季訊號。檢查費用是否為一次性項目，勿假設每一項都會持續或消失。從可售運能、載客率推乘客量，評估客運收益走低能否由運量補回，再把燃油及非燃油單位費用帶入。選擇對營業利益最關鍵的變數，給出逆轉結論的損益平衡門檻。把分項算成合併營收及營業利益，競爭解釋改變最關鍵的條件。""",
}
ARMS = {
    "direct": ("direct", False),
    "direct_closed": ("direct", True),
    "economic_raw": ("economic", False),
    "economic": ("economic", True),
}


def check(d):
    if not all(math.isfinite(x) for x in d.values() if x is not None):
        raise ValueError("nonfinite filing")
    if not (
        0 < d["passenger"] < d["total"]
        and 0 < d["fuel"] <= d["cost"]
        and 0 < d["rpm"] <= d["asm"]
        and abs(d["op"] + d["cost"] - d["total"]) <= 1.000001
    ):
        raise ValueError("check financial identities")
    return d


def drivers(row):
    d = check(row)
    return dict(
        yield_c=100 * d["passenger"] / d["rpm"],
        asm=d["asm"],
        load_pct=100 * d["rpm"] / d["asm"],
        other=d["total"] - d["passenger"],
        casm_c=100 * d["cost"] / d["asm"],
    )


def close(d):
    v = {k: d[k] for k in DRIVERS}
    if not all(math.isfinite(x) and x >= 0 for x in v.values()) or not (
        0 < v["load_pct"] <= 100 and min(v["asm"], v["yield_c"], v["casm_c"]) > 0
    ):
        raise ValueError("invalid drivers")
    rpm = v["asm"] * v["load_pct"] / 100
    passenger = v["yield_c"] * rpm / 100
    total = passenger + v["other"]
    cost = v["casm_c"] * v["asm"] / 100
    if not math.isfinite(total + cost):
        raise ValueError("overflow")
    return dict(
        **v, rpm=rpm, passenger=passenger, total=total, cost=cost, op=total - cost
    )


def anchor(c, adjust=False):
    now, old, last = [drivers(c[k]) for k in ("q1", "q1_prior", "q2_prior")]
    if adjust:
        for d, k in [(now, "q1"), (old, "q1_prior")]:
            row = c[k]
            d["casm_c"] = 100 * (row["cost"] - (row.get("special") or 0)) / row["asm"]
    v = {k: last[k] * now[k] / old[k] for k in DRIVERS}
    v["load_pct"] = min(100.0, v["load_pct"])
    return close(v)


def packet(c):
    def rounded(row):
        return {k: round(v, 6) if v is not None else None for k, v in row.items()}

    return {
        k: rounded(c[k] | drivers(c[k])) for k in ("q1_prior", "q1", "q2_prior")
    } | {"anchor": rounded(anchor(c))}


def inputs(year):
    if year not in YEARS:
        raise ValueError(year)
    cases = read(Path(f"benchmarks/airline_inputs_{year}.json"))
    if tuple(c["issuer"] for c in cases) != ISSUERS:
        raise ValueError("cohort mismatch")
    for c in cases:
        cut = date.fromisoformat(c["cutoff"])
        prior = date.fromisoformat(c["prior_source"]["reported"])
        if not (
            c["year"] == year == cut.year
            and prior.year == year - 1
            and c["cutoff"] == c["q1_source"]["reported"]
            and date(year, 3, 31) < cut < date(year, 6, 30)
            and 6 <= prior.month <= 9
        ):
            raise ValueError("filing outside allowed time window")
        for name in ("q1_source", "prior_source"):
            src = c[name]
            stamp = f"{year}0331" if name == "q1_source" else f"{year-1}0630"
            if stamp not in src["url"] or not all(
                src[k].startswith("https://www.sec.gov/Archives/")
                for k in ("index", "url")
            ):
                raise ValueError("source mismatch")
    return cases


def calibrate(c, m):
    share = c["q2_prior"]["passenger"] / c["q2_prior"]["total"]
    sigma = 5 * math.sqrt(0.35 + 0.65 * (share**2 + (1 - share) ** 2))
    b = float(2 * ndtr(1 / sigma) - 1)
    q = float(expit(log_ndtr((m - 1) / sigma) - log_ndtr((-m - 1) / sigma)))
    return dict(sigma=sigma, up_if_outside=q, probs=[(1 - b) * (1 - q), b, (1 - b) * q])


def zone(x):
    return "bull" if x > 1 + 1e-10 else "bear" if x < -1 - 1e-10 else "base"


def economic_path(c, raw, closed):
    try:
        implied = close(raw)
        amounts = {k: implied[k] if closed else raw[k] for k in ("total", "op")}
        if (
            not all(math.isfinite(x) for x in amounts.values())
            or amounts["total"] <= 0
            or amounts["op"] > amounts["total"]
        ):
            raise ValueError("invalid totals")
    except (ValueError, OverflowError) as e:
        return {"invalid": str(e)}
    reference = anchor(c)
    result = {
        "implied": implied,
        "unreconciled": {k: raw[k] - implied[k] for k in amounts},
    }
    for k, y in amounts.items():
        delta = 100 * (y - reference[k]) / c["q2_prior"]["total"]
        result[k] = dict(amount=y, pp=delta, zone=zone(delta), **calibrate(c, delta))
    return result


def derive(c, answers):
    output = {}
    for arm, (prompt, closed) in ARMS.items():
        output[arm] = {
            rank: economic_path(c, answers[prompt][rank], closed)
            for rank in ("first", "rival")
        }
    for name, d in [
        ("carry", anchor(c)),
        ("prior", c["q2_prior"] | drivers(c["q2_prior"])),
        ("special", anchor(c, True)),
    ]:
        output[name] = {"first": economic_path(c, d, False)}
    return output


def plan(cases):
    return dict(
        model=MODEL,
        prompts=PROMPTS,
        suffix=ev.SUFFIX,
        schema=SCHEMA,
        arms={k: list(v) for k, v in ARMS.items()},
        inputs_digest=digest(cases),
        protocol=(ROOT / "protocol.md").read_text(),
        code=sha256(Path(__file__).read_bytes()).hexdigest(),
        packets={c["issuer"]: packet(c) for c in cases},
    )


def run(year, limit=0, workers=1):
    cases = inputs(year)
    folder = ROOT / str(year)
    design = plan(cases)
    write_once(folder / "plan.json", design)
    store = ev.Store(folder, max_calls=limit)
    jobs = [(s, k) for s in ISSUERS for k in PROMPTS]
    random.Random(20261214 + year).shuffle(jobs)

    def one(job):
        s, k = job
        ans = request(
            store, f"{s}-{k}", MODEL, PROMPTS[k], design["packets"][s], SCHEMA
        )
        print(year, s, k, flush=True)
        return s, k, ans

    answers = {s: {} for s in ISSUERS}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for s, k, ans in pool.map(one, jobs):
            answers[s][k] = ans
    pred = {c["issuer"]: derive(c, answers[c["issuer"]]) for c in cases}
    seal = {}
    for name, obj in (("plan", design), ("answers", answers), ("predictions", pred)):
        write_once(folder / (name + ".json"), obj)
        seal[name] = digest(obj)
    write_once(folder / "seal.json", seal)
    return pred


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("year", type=int, choices=YEARS)
    parser.add_argument("--max-calls", type=int, default=0)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    run(args.year, args.max_calls, args.workers)
