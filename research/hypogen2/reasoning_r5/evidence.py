"""Historical filing extraction and a narrow, dated evidence interface."""

import json

from research.hypogen2.reasoning_r2.sources import digest, extract, read
from research.hypogen2.reasoning_r3.sources import (
    QUARTERS,
    YEARS,
    capture,
    cutoff,
    history,
    truth,
)

TAGS = {
    "inventory": (
        "InventoryNet",
        "InventoryFinishedGoodsNetOfAllowancesCustomerAdvancesAndProgressBillings",
    ),
    "receivables": (
        "AccountsReceivableNetCurrent",
        "AccountsNotesAndLoansReceivableNetCurrent",
    ),
}


def facts(raw):
    return json.loads(raw).get("facts", {}).get("us-gaap", {})


def lookup(gaap, periods, year, q, field):
    """Compare identical tags in the two original, same-season preceding filings."""
    if field not in TAGS or q not in QUARTERS:
        raise ValueError("unsupported query")
    keys = [f"{i}Q{q - 1}" for i in (year - 1, year)]
    if any(k not in periods or periods[k]["filed"] > cutoff(year, q) for k in keys):
        raise ValueError("missing or late source")
    result = {
        "field": field,
        "state": "missing",
        "tag": None,
        "change": None,
        "refs": [
            {k: periods[i][k] for k in ("accession", "filed", "end")} for i in keys
        ],
    }
    for tag in TAGS[field]:
        rows = gaap.get(tag, {}).get("units", {}).get("USD", [])
        values = []
        for key in keys:
            ref = periods[key]
            matches = {
                r["val"]
                for r in rows
                if r.get("accn") == ref["accession"]
                and r.get("filed") == ref["filed"]
                and r.get("end") == ref["end"]
                and r.get("form") == "10-Q"
                and not r.get("start")
            }
            if len(matches) != 1 or min(matches) < 0:
                break
            values.append(next(iter(matches)) / 1e6)
        if len(values) == 2:
            change = (
                values[1] / periods[keys[1]]["level"]["R"]
                - values[0] / periods[keys[0]]["level"]["R"]
            )
            result.update(
                tag=tag,
                values=values,
                change=change,
                state="high"
                if change > 0.05
                else ("low" if change < -0.05 else "flat"),
            )
            break
    return result


def training(root):
    out = []
    for issuer in read(root / "r4audit.json"):
        cik = issuer["cik"]
        raw = capture(root, cik)
        if digest(raw) != issuer["sha256"]:
            raise ValueError("changed historical snapshot")
        periods = extract(raw, cik, until="2025-12-15", first_year=2013)
        gaap = facts(raw)
        for year in YEARS:
            for q in QUARTERS:
                h = history(periods, year, q)
                y = truth(periods, year, q)
                if h and y:
                    signals = {
                        f: lookup(gaap, periods, year, q, f)["state"] for f in TAGS
                    }
                    out.append(
                        {
                            "issuer": cik,
                            "year": year,
                            "quarter": q,
                            "history": h,
                            "target": y,
                            "signals": signals,
                        }
                    )
    return out
