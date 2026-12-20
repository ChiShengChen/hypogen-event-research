"""Only event-day and earlier observations may enter the reaction adapter."""

import json
from collections import Counter

from research_app.desk import reaction

from ..desk_v9.evaluate import direction


def load(path):
    return json.loads(path.read_bytes())


def index(rows):
    table = {r["date"]: r for r in rows}
    if len(rows) != len(table) or list(table) != sorted(table):
        raise ValueError("invalid session calendar")
    return table


def request(event, prior, bars):
    ts = event["at"]
    if event["date"] != ts[:10] or (event["time"] and event["time"] != ts[11:16]):
        raise ValueError("event timestamp mismatch")
    basis = prior["eps_basis"]
    if ("稀釋" in event["summary"]) != (basis == "diluted"):
        raise ValueError("ambiguous announcement basis")
    return reaction.ReactionRequest(
        kind=reaction.VERSION,
        code=event["id"],
        period=event["period"],
        eps_basis=basis,
        eps=event["eps"],
        source=event["url"],
        published_at=ts,
        obtained_at=ts,
        as_of=ts,
        precision="time" if event["time"] else "date",
        prior=prior,
        market_source="https://www.twse.com.tw/zh/trading/historical/mi-index.html",
        bars=bars,
    )


def outcome(calendar, prices, day, h):
    dates = list(calendar)
    i = dates.index(day) + 1
    window = dates[i : i + h]
    if len(window) != h or any(d not in prices for d in window):
        return None

    def gross(series):
        return series[window[-1]]["c"] / series[window[0]]["o"]

    return direction(gross(prices), gross(calendar))


def replay(data):
    cases = load(data / "hypogen-analyst.json")["cases"]
    settled = load(data / "hypogen-analyst-results.json")["cases"]
    benchmark = index(load(data / "price-TAIEX.json"))
    prices = {}
    pending = []
    seen = set()
    skipped = Counter()
    for event in load(data / "events.json")["events"]:
        if event["kind"] != "財報":
            continue
        c, period, day = event["id"], event["period"], event["date"]
        if (c, period) in seen:
            raise ValueError("duplicate announcement")
        seen.add((c, period))
        year_ago = str(int(period[:4]) - 1) + period[4:]
        sources = [
            cases.get(c, {}).get("packet", {}),
            settled.get(c, {}).get("actual", {}),
        ]
        refs = [
            {
                "code": s["code"],
                "eps_basis": s["eps_basis"],
                "period": year_ago,
                "eps": q["eps"],
                "published": q["published"],
                "source": q["source"],
            }
            for s in sources
            for q in s.get("quarters", [])
            if q["period"] == year_ago and q["published"] < day
        ]
        if len(refs) != 1 or not event.get("url") or not refs[0]["source"]:
            skipped["prior_or_source"] += 1
            continue
        if c not in prices:
            prices[c] = index(load(data / f"price-{c}.json"))
        days = [d for d in benchmark if d <= day][-21:]
        if len(days) != 21 or days[-1] != day or any(d not in prices[c] for d in days):
            skipped["past_sessions"] += 1
            continue
        bars = [
            {"date": d, "issuer": prices[c][d]["c"], "taiex": benchmark[d]["c"]}
            for d in days
        ]
        x = request(event, refs[0], bars)
        pending.append((c, day, reaction.forecast(x)))
    result = {"announcements": len(seen), "skipped": dict(skipped)}
    for key in ("time", "date"):
        rows = [r for r in pending if r[2]["precision"] == key]
        block = {"n": len(rows), "issuers": len({c for c, _, _ in rows})}
        for h in (1, 5):
            hits = Counter()
            calls = Counter()
            n = 0
            for c, day, report in rows:
                actual = outcome(benchmark, prices[c], day, h)
                if actual is None:
                    continue
                n += 1
                for arm, side in {
                    "v18": report["direction"],
                    "positive": 1,
                    "eps": direction(report["eps_signal"], 0),
                    "reversal": direction(-report["relative_runup"], 0),
                }.items():
                    if side:
                        calls[arm] += 1
                        hits[arm] += int(side == actual)
            block[f"d{h}"] = {"scored": n, "hits": dict(hits), "calls": dict(calls)}
        result[key] = block
    return result
