"""Reproduce local question decomposition and two hypothetical V25 accounting checks, offline."""

import json
from decimal import Decimal
from pathlib import Path

from research_app import causal_graph as graph
from research_app.causal_model import Actual, Finding, Plan, evaluate, score

HERE = Path(__file__).parent
ARCHIVE = json.loads((HERE.parent / "review/results.json").read_text(encoding="utf-8"))
GPU = {
    "id": "G1",
    "question": "雲端商自研 ASIC 會讓既有 GPU 供應商當季出貨和淨價一起下滑嗎？",
    "mechanism": "替代方案能交付且總成本較低，原任務遷移後釋出的容量未能轉售，剩餘訂單也可能被要求降價。",
    "rival": "整體需求降溫，即使沒有新晶片也會減少採購。",
    "period": "假設 2024 年第四季",
    "driver": "volume",
    "status": "needs_inputs",
    "evidence_ids": [],
}
SIM = {"published_at": "2025-01-20T00:00:00Z", "obtained_at": "2025-01-21T00:00:00Z"}


def plan(card, baseline, assumptions):
    return Plan(
        card_id=card["id"],
        original_sha256=graph.digest(card),
        graph=graph.local(card),
        assumptions=assumptions,
        baseline=baseline,
        tolerance="0.01",
    )


def gpu():
    baseline = {
        "key": {
            "issuer": "假設 GPU 供應商",
            "currency": "USD",
            "basis": "US_GAAP",
            "scope": "consolidated",
            "metric": "eps",
            "duration": "quarter",
            "period_end": "2024-12-31",
        },
        "revenue": 10000,
        "gross_margin": "0.4",
        "opex": 2000,
        "diluted_shares": 1000,
        "tax_rate": "0.2",
        "other_after_tax": 0,
        "product": {"recognized": 100, "net_price": 100, "unit_cogs": 60},
        "source": "模擬案例，沒有使用真實公司數據",
    }
    return plan(
        GPU,
        baseline,
        {
            "fit": {"prior": 0.9, "threshold": 80, "rationale": "假設至少八成任務符合規格"},
            "cost": {"prior": 0.8, "threshold": 12, "test": "le", "rationale": "假設剩餘合約長度為十二個月"},
            "migration": {"prior": 0.65, "threshold": 10, "rationale": "假設需遷移至少一成的原任務"},
            "net": {
                "prior": 0.8,
                "threshold": 1000,
                "effects": {"recognized": -10},
                "rationale": "每百個未再售小時少認列一件，假設缺口一千小時",
            },
            "price": {
                "prior": 0.7,
                "threshold": 5,
                "effects": {"net_price": -5},
                "rationale": "假設剩餘採購每件少收五元",
            },
            "rival": {
                "prior": 0.2,
                "threshold": 5,
                "effects": {"recognized": -5},
                "rationale": "景氣降溫可獨立減少五件，假設與移轉訂單不重疊",
            },
        },
    )


def supplier():
    x = ARCHIVE["supplier_S2_F1"]["case"]
    m = x["model"]
    base = {
        k: m[k] for k in ("revenue", "gross_margin", "opex", "tax_rate", "other_after_tax", "diluted_shares")
    }
    base.update(key=x["key"], source=x["baseline_source"], product=m["before"])
    effects = {k: Decimal(v) - Decimal(m["before"][k]) for k, v in m["after"].items()}
    effects["opex"] = m["opex_delta"]
    return plan(
        ARCHIVE["cards"][3]["card"],
        base,
        {
            "qualified": {"prior": 0.85, "threshold": 200000, "rationale": "假設有足夠合格產能"},
            "allocation": {"prior": 0.7, "threshold": 200000, "rationale": "假設同一車廠改配二十萬件"},
            "recognition": {
                "prior": 0.9,
                "threshold": 200000,
                "effects": effects,
                "rationale": x["assumption"],
            },
            "rival": {"prior": 0.25, "rationale": "補庫是另一解釋，未另計金額以免重複計入"},
        },
    )


def observation(p, node_id, value):
    n = next(n for n in p.graph.nodes if n.id == node_id)
    return Finding(
        node_id=node_id,
        value=value,
        unit=n.unit,
        note="按事先指定門檻比對",
        source="模擬紀錄 " + node_id,
        quote=f"模擬觀測 {n.metric} {value} {n.unit}",
        **SIM,
    )


def run():
    drafts = [dict(case=r["case"], **graph.generate({}, r["card"])) for r in ARCHIVE["cards"]]
    supply = supplier()
    supplier_result = evaluate(supply)
    assert supplier_result["scenarios"]["thesis"] == ARCHIVE["supplier_S2_F1"]["forecast"]
    p = gpu()
    frozen = evaluate(p)
    actual = Actual(key=p.baseline.key, source="模擬損益表", quote="假設稀釋 EPS 0.92", eps="0.92", **SIM)
    findings = [observation(p, n, v) for n, v in [("fit", 90), ("cost", 9), ("migration", 2)]]
    trace = []
    for i in range(len(findings) + 1):
        r = evaluate(p, findings[:i])
        trace.append(
            dict(
                after=findings[i - 1].node_id if i else None,
                **{
                    k: r[k]
                    for k in ("chain_probability", "weakest", "next_check", "expected_eps", "mechanism")
                },
            )
        )
    result = evaluate(p, findings)
    return {
        "mode": "offline_illustrative_only",
        "archives": drafts,
        "supplier": {"plan": supply.model_dump(mode="json"), "result": supplier_result},
        "gpu": {
            "card": GPU,
            "plan": p.model_dump(mode="json"),
            "frozen": frozen,
            "findings": [x.model_dump(mode="json") for x in findings],
            "trace": trace,
            "current": result,
            "actual": actual.model_dump(mode="json"),
            "score": score(p, frozen, result, actual),
        },
    }


if __name__ == "__main__":
    data = run()
    print(data["gpu"]["trace"])
    print(data["gpu"]["score"])
    (HERE / "results.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
