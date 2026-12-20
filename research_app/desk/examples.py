"""Pure synthetic data for local walkthroughs. No external license or API key required."""

from .. import analyst_numbers as v1
from ..tw_earnings import ym


def example():
    totals = [900, 935, 960, 1000, 1030, 950, 910, 940, 960, 930, 920, 950, 1000, 1040]
    history = {}
    first = 12 * 2022
    for i, total in enumerate(totals):
        for j, x in enumerate((0.32, 0.33, 0.35)):
            history[ym(first + 3 * i + j)] = round(total * x, 3)
    quarters = []
    for i, gm in enumerate((150, 171, 170, 143, 114, 124, 135, 146), 6):
        target = v1.quarter(first, i)
        operating = gm - 158
        quarters.append(
            {
                "period": target,
                "published": ym(first + 3 * i + 3) + "-22",
                "gross_m": gm,
                "operating_m": operating,
                "net_m": operating + 5,
                "eps": (operating + 5) / 100,
                "shares_m": 100,
                "revenue_m": totals[i],
                "source": "https://example.org/fiction/earnings/" + target,
            }
        )
    packet = {
        "as_of": "2025-09-20",
        "code": "0001",
        "eps_basis": "basic",
        "unit": "TWD_m",
        "locator": "合成示範損益表第 1 頁",
        "quarters": quarters,
        "sales": {
            "brief": {
                "target": "2025Q3",
                "history": history,
                "event": {
                    "code": "0001",
                    "issuer": "東嶼晶材（示範）",
                    "published": "2025-07-22",
                    "source": "https://example.org/fiction/earnings/2025Q2",
                    "locator": "合成資料",
                    "news": "產能利用率逐步回升，另有一次性收益待核實。",
                    "reported_previous_m": 1040,
                },
            },
            "observations": [
                {
                    "month": "2025-07",
                    "sales_m": 350,
                    "source": "https://example.org/fiction/jul",
                    "available": "2025-08-10",
                },
                {
                    "month": "2025-08",
                    "sales_m": 355,
                    "source": "https://example.org/fiction/aug",
                    "available": "2025-09-10",
                },
            ],
        },
        "history_sources": {
            str(y): "https://example.org/fiction/monthly/" + str(y)
            for y in range(2022, 2026)
        },
    }
    catalog = [
        {
            "code": "0001",
            "period": "2025Q3",
            "field": k,
            "value": v,
            "published": "2025-09-12",
            "obtained": "2025-09-13",
            "locator": name,
            "source": "https://example.org/fiction/" + k,
        }
        for k, v, name in (
            ("gross_pct", 14.9, "合成資料，預期毛利率"),
            ("below_delta_m", 12, "合成資料，業外稅後增額"),
            ("volume_ratio", 1.03, "合成資料，同口徑出貨量季比"),
        )
    ]
    return {
        "origin": "example",
        "data": {"packet": packet, "sector": "合成材料", "evidence": []},
        "budget": 3,
        "catalog": catalog,
    }


def actual_example():
    return {
        "code": "0001",
        "basis": "basic",
        "unit": "TWD_m",
        "locator": "合成財報綜合損益表",
        "actual": {
            "period": "2025Q3",
            "published": "2025-10-22",
            "revenue_m": 1090,
            "gross_m": 165,
            "operating_m": 7,
            "net_m": 19,
            "eps": 0.19,
            "shares_m": 100,
            "source": "https://example.org/fiction/2025Q3",
        },
    }


def strategy_example():
    """Shift only dates, periods and synthetic source labels by one year."""
    import json
    import re

    def advance(obj):
        return json.loads(
            re.sub(r"202[2-5]", lambda m: str(int(m[0]) + 1), json.dumps(obj))
        )

    sample = advance(example())
    sample.update(catalog=[], budget=2, query_cost=0.001)
    return {"submission": sample, "settlement": advance(actual_example())}


def integrated_example():
    """A fictional demand shock with two distinct paths to issuer 0001."""
    sample = strategy_example()
    sub = sample["submission"]
    packet = sub["data"]["packet"]
    packet["as_of"] = "2026-09-30"
    for q in [*packet["quarters"], sample["settlement"]["actual"]]:
        for name in ("gross_m", "operating_m", "net_m"):
            q[name] += 56
        q["eps"] = q["net_m"] / q["shares_m"]

    def receipt(name):
        return {
            "published": "2026-09-02",
            "obtained": "2026-09-03",
            "source": "https://example.org/fiction/" + name,
            "locator": "合成示範 " + name,
        }

    sub["research_options"] = {
        "stopping": "v13",
        "chain": {
            "event": {
                **receipt("event"),
                "event_day": "2026-09-01",
                "actor": "BUY",
                "change_pct": -20,
                "description": "合成客戶因去庫存削減訂單",
            },
            "links": [
                {
                    **receipt("module"),
                    "origin": "BUY",
                    "destination": "MID",
                    "product": "模組",
                    "kind": "orders",
                    "lag_days": 5,
                    "exposure": 0.5,
                },
                {
                    **receipt("material"),
                    "origin": "MID",
                    "destination": "0001",
                    "product": "基板",
                    "kind": "orders",
                    "lag_days": 8,
                    "exposure": 0.3,
                },
                {
                    **receipt("alternative"),
                    "origin": "BUY",
                    "destination": "0001",
                    "product": "已認證替代料",
                    "kind": "substitution",
                    "lag_days": 25,
                    "exposure": 0.1,
                },
            ],
            "incremental_net_pct": 15,
        },
        "market": {
            **receipt("breadth"),
            "month": "2026-09",
            "published": "2026-09-30",
            "obtained": "2026-09-30",
            "breadth": 0.38,
            "prior_breadth": 0.69,
            "turbulence": 1.1,
            "n": 925,
        },
        "consensus": {
            **receipt("consensus"),
            "code": "0001",
            "fiscal_year": 2026,
            "basis": "basic",
            "eps": 1.7,
            "analysts": 6,
        },
    }
    sub["pricing"] = {
        "code": "0001",
        "as_of": packet["as_of"],
        "source": "https://example.org/fiction/close",
        "locator": "合成月底行情",
        "close": 19.4,
        "comparable": True,
        "history_pe": {f"2026-{i:02d}": 13 + i / 3 for i in range(1, 10)},
        "peers": {str(1100 + i): 12 + i for i in range(6)},
    }
    return sample


def reaction_example():
    from datetime import date, timedelta

    ts = "2025-10-22T15:30:00+08:00"
    days = [date.fromisoformat(ts[:10]) - timedelta(days=i) for i in range(35)]
    sessions = [d for d in days if d.weekday() < 5][:21][::-1]
    return {
        "kind": "hypogen.reaction.v1",
        "code": "0001",
        "period": "2025Q3",
        "eps_basis": "basic",
        "eps": 2.1,
        "source": "https://example.org/release",
        "published_at": ts,
        "obtained_at": ts,
        "as_of": ts,
        "precision": "time",
        "prior": {
            "code": "0001",
            "period": "2024Q3",
            "eps_basis": "basic",
            "eps": 1.8,
            "published": "2024-10-22",
            "source": "https://example.org/prior",
        },
        "market_source": "https://example.org/closes",
        "bars": [
            {"date": d.isoformat(), "issuer": 98 + i / 10, "taiex": 20000 + i * 5}
            for i, d in enumerate(sessions)
        ],
    }
