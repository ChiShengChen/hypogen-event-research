"""Generate once per arm. This module never reads FY26 Q2 outcomes."""

from __future__ import annotations
import argparse
import hashlib
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from research import (
    identification as spec,
    identification_joint as joint,
    economic_eval as ev,
)
from research.statement_study import request
from research.counterfactual_run import write_once
from research.counterfactual import digest

INPUT = Path("benchmarks/joint_forecast_2026.json")
ROOT = Path("docs/experiments/joint-forecast-2026")
MODEL = ev.MODELS["Astra"]
SEED = 20261214
ARMS = (*spec.ARMS, "numeric")
S = ("bear", "base", "bull")
NUMERIC = """
額外任務。請先獨立估計 A、B、other 在 Q2 的年增率相對 Q1 年增率會改變幾個百分點。
shift 逐項寫下主觀第十、第五十及第九十百分位 p10 < p50 < p90 與 reason。正號為加速、負號為減速。
這是整體無條件分布，不是指定某一多空劇本下的假設。量級用業務占比及本季訊號評估，
沒有明確訊號時以延續附近為中心並保留不確定性。勿把條件門檻當最可能預測。
仍獨立填 forecast，並將每立場最可信劇本放第一。每條路徑另填 amounts，分別給 A、B 和 other
相對各自參照金額的差額範圍 lo 至 hi，單位是百萬美元，含兩端，可有負值。
寫的是讓該條業務劇本成立的差額範圍，須涵蓋你願意押注的幅度，兩端必須有限且 lo < hi。
三項要能合成該立場，A、B 方向要相容，觀望寫觸發改判的區間。文字提及金額請與此範圍一致。
這些均為事前假設，絕非公司數字。數據不足可少寫路徑。"""
NUMBER = {"type": "number"}
QUANT = ev._object(p10=NUMBER, p50=NUMBER, p90=NUMBER, reason=spec.TEXT)
RANGE = ev._object(lo=NUMBER, hi=NUMBER)
LINES = ("A", "B", "other")
NUMPATH = ev._object(
    **spec.PATH["properties"], amounts=ev._object(**{k: RANGE for k in LINES})
)
NUMGROUP = ev._object(
    paths={"type": "array", "items": NUMPATH, "maxItems": 2}, gap=spec.TEXT
)
NUMREPLY = ev._object(
    shift=ev._object(**{k: QUANT for k in LINES}),
    forecast=spec.REPLY["properties"]["forecast"],
    **{s: NUMGROUP for s in spec.STANCES},
)
PROMPTS = {**joint.PROMPTS, "numeric": joint.PROMPTS["contrast"] + NUMERIC}
RULES = [
    "Historical adjacent fiscal year test of the original 8 issuers. ADBE excluded at Q1 due to merged segments. No Q2 FY26 outcomes supplied. No fitting. WMT FY26 Q1 in 2025.",
    "One call per issuer per arm. Direct and joint prompts identical to PR90, numeric adds distribution and amount fields. No repair. No blind judge in this forecast study.",
    "Primary: equal issuer mean RPS difference numeric joint distribution minus direct native forecast. Exact two-sided sign flips across issuers. Lower is better.",
    "Secondary: native contrast and native numeric, uniform, always base, symmetric 5pp SD growth-change prior. Conditional first and joint hits use original metrics. No after-the-fact selection.",
    "Use 65536 scrambled Sobol 4D points, seed 20261214. Gaussian copula common variance fraction .35. Piecewise normal on growth changes through p10,p50,p90, truncate segment sales at zero. Sensitivity rho=0,.7. Invalid quantiles fall back to 5pp zero-centered prior per line, flagged.",
    "27 cells: consolidated revenue zone crossed with 3x3 line signatures. Prior uses no Q2 observations. Rank already-written, quote-valid paths by cell mass within each stance, stable ties. No new claims. Keep missing probability separate. For contrast use prior for ranking, preserve native revenue probabilities. Numeric ranking ignores interval width.",
    "Amount checks separately require both declared A/B intervals, then all three, as well as the direction signature on the realized stance. Also require zone for unconditional success. Positions cannot be changed after labels. No claims of causal validation.",
    "If reporting definition or prior comparator changed, or data unavailable, mark unresolved. Do not impute outcomes. No results-dependent issuer replacements.",
]


def generate(root=ROOT, limit=0, workers=1):
    cases = spec.cases(INPUT)
    schema = {m: NUMREPLY if m == "numeric" else spec.REPLY for m in ARMS}
    plan = dict(
        base="b751a0ef7616d126d2698f83159256bc579bb207",
        model=MODEL,
        seed=SEED,
        rules=RULES,
        script=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        cases=[joint.packet(c) for c in cases],
        excluded={
            "ADBE": "https://www.adobe.com/cc-shared/assets/investor-relations/pdfs/adbe-10q-q126-final.pdf#page=23"
        },
        extra_source={
            "AAPL": "https://www.apple.com/newsroom/2026/01/apple-reports-first-quarter-results/"
        },
        prompts=PROMPTS,
        suffix=ev.SUFFIX,
        schema=schema,
    )
    write_once(root / "plan.json", plan)
    print("Plan", digest(plan), flush=True)
    store = ev.Store(root, max_calls=limit)
    jobs = [(c, m) for c in cases for m in ARMS]
    random.Random(SEED).shuffle(jobs)

    def invoke(c, m):
        return request(
            store, f"{c.issuer}-{m}", MODEL, PROMPTS[m], joint.packet(c), schema[m]
        )

    replies = {}
    with ThreadPoolExecutor(workers) as pool:
        futures = {pool.submit(invoke, c, m): (c.issuer, m) for c, m in jobs}
        for f in as_completed(futures):
            tag = futures[f]
            replies[tag] = f.result()
            print(len(replies), tag, flush=True)
    ans = {c.issuer: {m: replies[c.issuer, m] for m in ARMS} for c in cases}
    write_once(root / "answers.json", ans)
    write_once(root / "seal.json", dict(plan=digest(plan), answers=digest(ans)))
    print("Answers", digest(ans), "new calls", store.calls, flush=True)
    return ans


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--max-calls", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    generate(limit=a.max_calls, workers=a.workers)
