"""Deterministic roster with separate, never-scored comparison companies."""

import re

from research.hypogen2.reasoning_r2.sources import digest, read
from research.hypogen2.reasoning_r7.cohort import EXCLUDE
from research.hypogen2.reasoning_r7.cohort import LOCKS as OLD

LOCKS = {
    **OLD,
    "r7audit.json": "e776c1a7e385427d6f9d7400c213ea64b1244ce7569d49ad78a5e631561cf932",
    "context.json": "04e13f1ee884734d55c7f7598bcf075ef9834051fd25db714ec63cf6ac95a6f5",
}


def roster(root):
    for k, v in LOCKS.items():
        if digest((root / k).read_bytes()) != v:
            raise ValueError("changed registry " + k)
    past = [r for k in LOCKS if k != "tickers.json" for r in read(root / k)]
    blocked = {x["cik"] for x in past} | {"0000032604"}
    names = {x["ticker"] for x in past}
    fresh = {}
    for item in list(read(root / "tickers.json").values())[:6000]:
        c = str(item["cik_str"]).zfill(10)
        t = item["ticker"]
        if c in blocked or t in names or not re.fullmatch("[A-Z]{2,4}", t):
            continue
        if EXCLUDE.search(item["title"]) or not re.search(
            r"\b(INC|CORP|COMPANY|CO|HOLDINGS)\b", item["title"], re.IGNORECASE
        ):
            continue
        fresh.setdefault(c, {"cik": c, "ticker": t})
    if len(fresh) < 200:
        raise ValueError("short registry")
    return list(fresh.values())[:200]
