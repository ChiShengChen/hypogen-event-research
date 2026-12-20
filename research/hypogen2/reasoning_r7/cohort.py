"""A fixed fresh slate, independent of the evidence and evaluation labels."""

import re
from hashlib import sha256

from research.hypogen2.reasoning_r2.sources import digest, read
from research.hypogen2.reasoning_r6.cohort import EXCLUDE
from research.hypogen2.reasoning_r6.cohort import LOCKS as PRIOR

LOCKS = {
    **PRIOR,
    "r6audit.json": "a2c8328ced3e1dcd3203238cc8b2cf9a1644f8befc166af3df9ed07043722687",
}
N = 100


def roster(root):
    for name, expected in LOCKS.items():
        if digest((root / name).read_bytes()) != expected:
            raise ValueError("changed screening input")
    old = [r for name in LOCKS if name != "tickers.json" for r in read(root / name)]
    blocked = {r["cik"] for r in old} | {"0000032604"}
    tickers = {r["ticker"] for r in old}
    pool = {}
    for row in list(read(root / "tickers.json").values())[:6000]:
        c = str(row["cik_str"]).zfill(10)
        t = row["ticker"]
        if c in blocked or t in tickers or not re.fullmatch("[A-Z]{2,4}", t):
            continue
        if EXCLUDE.search(row["title"]) or not re.search(
            r"\b(INC|CORP|COMPANY|CO|HOLDINGS)\b", row["title"], re.IGNORECASE
        ):
            continue
        pool.setdefault(c, {"cik": c, "ticker": t})
    if len(pool) < N:
        raise ValueError("short roster")
    return [
        pool[c]
        for c in sorted(
            pool, key=lambda k: sha256(("r7-loop/v1/" + k).encode()).digest()
        )[:N]
    ]
