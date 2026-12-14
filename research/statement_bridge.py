"""Exploratory annual comparison on the subset with a prior Q4. Never infer a product cause from a line item."""

from __future__ import annotations

import argparse
import hashlib
import random
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import model_validator

from research import economic_eval as ev, statement_generation as gen, statement_study as study
from research import statement_evaluation as score, statement_paths as paths
from research.counterfactual_run import write_once


class Prior(gen.Schema):
    issuer: gen.Nonempty
    period_end: date
    reported: date
    revenue_m: Decimal
    gross_profit_m: Decimal
    op_income_m: Decimal
    source: gen.Nonempty


class Matched(gen.Snapshot):
    prior: Prior

    @model_validator(mode="after")
    def available(self):
        p = self.prior
        if (
            p.issuer != self.issuer
            or p.revenue_m <= 0
            or not p.period_end <= p.reported <= self.cutoff
            or not 100 <= (self.cutoff - p.period_end).days <= 290
        ):
            raise ValueError("unavailable prior Q4 or wrong issuer")
        return self

    def axes(self):
        return super().axes() | {"bridge": "同比 |毛利率變化| > |其他營業淨負擔率變化|，同幅留待查"}

    def packet(self):
        return super().packet() | {
            "previous_Q4": self.prior.model_dump(mode="json"),
            "definitions": "營業利益率=毛利率−其他營業淨負擔率。其他營業淨負擔率=(毛利−營業利益)/營收。"
            "bridge 比較兩項比率的同比變化絕對值，僅辨認會計貢獻。",
        }

    def bridge_terms(self, actual):
        if not 350 <= (actual.period_end - self.prior.period_end).days <= 380:
            raise ValueError("not the corresponding fiscal quarter")
        a, b = self.prior, actual
        if b.revenue_m is None or b.revenue_m <= 0 or b.gross_profit_m is None or b.op_income_m is None:
            return None
        denom = a.revenue_m * b.revenue_m
        dg = b.gross_profit_m * a.revenue_m - a.gross_profit_m * b.revenue_m
        op = b.op_income_m * a.revenue_m - a.op_income_m * b.revenue_m
        burden = dg - op
        return {
            "gross_pp": float(100 * dg / denom),
            "burden_pp": float(100 * burden / denom),
            "operating_pp": float(100 * op / denom),
            "higher": abs(dg) > abs(burden) if abs(dg) != abs(burden) else None,
        }


class Branch(gen.Branch):
    axis: Literal["gross_margin", "operating_income", "eps", "bridge"]


DRIVERS = gen.DRIVERS + ("gross_margin", "net_burden")
GUIDE = """本輪要辨認財報能直接核對的會計傳導途徑。不要把合併數字解讀為已證明的產品或需求原因。
各立場先固定第四季營收比較區間，再分解營業利益率與上年同期的差異。優先比較毛利率變化與其他營業淨負擔率變化。
思考兩條可獨立成立的經濟途徑，例如收入變化伴隨毛利轉換率改變，或收入變化未帶動同幅費用變化。
用去年同期公開金額作基準。說明對應的經濟約束和何種觀察可推翻它。不要只把檢驗式正反各寫一次。
可把未來成本、費用或銷量當明示條件，但不得當事實。引用已有前提，拒絕虛構費用衝擊。
在同一立場保留兩個可驗的不同機制。若觀望，提出兩條等第四季報表公布後可執行的改判規則，說明要核對的科目。
若兩條明確給定哪項貢獻較大，則 bridge 條件機率可取 100 或 0。若條件不足以確定方向則如實估計或留缺。"""
PROMPTS = {"direct": gen.COMMON, "bridge": gen.COMMON + GUIDE}


def schema(c):
    obj = gen.response_schema(c)
    for s in gen.STANCES:
        props = obj["properties"][s]["properties"]["paths"]["items"]["properties"]
        props["driver"] = {"type": "string", "enum": list(DRIVERS)}
    return obj


def subset():
    cases = study.inputs()
    earlier = {a.id: a for a in score.actuals(cases)}
    selected = []
    for c in cases:
        ticker, year, _ = c.id.split("-")
        last = earlier.get(f"{ticker}-{int(year)-1}-Q2")
        if not last or last.reported > c.cutoff:
            continue
        prior = Prior(**{k: getattr(last, k) for k in Prior.model_fields})
        evidence = c.evidence | {
            "Y": gen.Source(
                source=last.source,
                available=last.reported,
                text=f"上年同財季合併營收 {last.revenue_m}、毛利 {last.gross_profit_m}、營業利益 {last.op_income_m} 百萬美元。",
            )
        }
        selected.append(Matched(**(c.model_dump() | {"evidence": evidence, "prior": prior})))
    return selected


def run(folder, workers=1, limit=0):
    cases = subset()
    rng = random.Random("bridge-20261214")
    orders = {}
    for judge in study.JUDGES:
        ids = [c.id for c in cases]
        rng.shuffle(ids)
        for i, key in enumerate(ids):
            orders[key + "-" + judge] = ["direct", "bridge"] if i % 2 else ["bridge", "direct"]
    spec = {
        "order": orders,
        "models": [study.GENERATOR, study.JUDGES],
        "prompts": PROMPTS,
        "judge": gen.JUDGE,
        "cases": [c.packet() for c in cases],
        "schema": {c.id: schema(c) for c in cases},
        "script": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "purpose": "Exploratory diagnostic after inspecting earlier outcomes. Identical prior Q4 "
        "and tests in both arms. Retain the same primary definition and judge instructions.",
    }
    write_once(folder / "plan.json", spec)
    store = ev.Store(folder, max_calls=limit)

    def generate(job):
        c, arm = job
        return study.request(store, c.id + "-" + arm, study.GENERATOR, PROMPTS[arm], c.packet(), schema(c))

    def vote(job):
        c, j, flip = job
        tag = c.id + "-" + j
        a, b = orders[tag][:: -1 if flip else 1]
        payload = {"packet": c.packet(), "A": raw[c.id][a], "B": raw[c.id][b]}
        return study.request(store, tag + "-" + str(flip), study.JUDGES[j], gen.JUDGE, payload, gen.VOTE)

    jobs = [(c, m) for c in cases for m in PROMPTS]
    rng.shuffle(jobs)
    with ThreadPoolExecutor(workers) as pool:
        raw = {c.id: {} for c in cases}
        for (c, m), answer in zip(jobs, pool.map(generate, jobs), strict=True):
            raw[c.id][m] = answer
        write_once(folder / "predictions.json", raw)
        print("Prior-year experiment sealed.", flush=True)
        reviews = [(c, j, k) for c in cases for j in study.JUDGES for k in (0, 1)]
        rng.shuffle(reviews)
        list(pool.map(vote, reviews))
    print("Verified requests, new calls:", store.calls, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--max-calls", type=int, default=0)
    opts = p.parse_args()
    if opts.max_calls < 0 or opts.workers < 1:
        p.error("invalid budget")
    run(opts.out, opts.workers, opts.max_calls)
