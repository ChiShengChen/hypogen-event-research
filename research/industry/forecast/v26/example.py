"""Twelve synthetic workloads. No actual issuer data or labels for the current event."""

from research.industry.forecast.v25.study import gpu
from research_app.historical_estimates import Direct, estimate_direct

from .study import HERE, old


def example():
    p = gpu().model_dump(mode="json")
    assumptions = p.pop("assumptions")
    rows = []
    for i in range(1, 13):
        states = dict(
            fit=i != 12,
            cost=i <= 10,
            migration=i <= 8,
            net=i <= 6 if i != 8 else None,
            price=i <= 7,
            rival=i in (2, 6, 10),
        )
        deltas = {}
        if states["net"]:
            deltas["net"] = {"recognized": -2 * i - 3}
        if states["price"]:
            deltas["price"] = {"net_price": -1 - i}
        if states["rival"]:
            deltas["rival"] = {"recognized": -5}
        names = dict(
            fit="相容", cost="回本", migration="移轉", net="容量未再售", price="折讓", rival="需求降溫"
        )
        notes = "、".join(
            f"{names[k]}{'未知' if v is None else '成立' if v else '未成立'}" for k, v in states.items()
        )
        changes = "、".join(f"{k} {next(iter(d.values()))}" for k, d in deltas.items())
        rows.append(
            dict(
                case_id=f"sim-{i}",
                source=f"模擬紀錄 {i}",
                quote=f"模擬批次 {i}。{notes}。增量 {changes or '無'}。",
                published_at=f"2023-{i:02}-20T00:00:00Z",
                obtained_at=f"2023-{i:02}-21T00:00:00Z",
                states=states,
                effects=deltas,
            )
        )
    return Direct(
        **p,
        kind="direct",
        cases=rows,
        comparability="教學用模擬案例。每批起始 100 件、淨價 100 美元，所有判讀沿用相同門檻。增量分開歸因。",
        drivers={k: list(v["effects"]) for k, v in assumptions.items() if v["effects"]},
        checks={k: {field: v[field] for field in ("threshold", "test")} for k, v in assumptions.items()},
    )


def run():
    from research.industry.forecast.v25.study import GPU

    req = example()
    report = dict(forecast_translation={"cards": [GPU]}, as_of="2024-09-30T12:00:00Z")
    result = estimate_direct(report, req)
    return {"inputs": req.model_dump(mode="json"), "result": result}


if __name__ == "__main__":
    data = run()
    old.save(HERE / "gpu.json", data)
    print(data["result"]["nodes"]["net"])
