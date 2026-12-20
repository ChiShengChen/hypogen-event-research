"""Resolve a test slate from metadata only. Identifiers stay in the private bundle."""

import json
import re
from hashlib import sha256

from research.hypogen2.reasoning_r2.cohort import exclude
from research.hypogen2.reasoning_r2.sources import read

EXCLUDE = re.compile(
    r"BANK|BANC|FUND|INVEST|TRUST|THERAP|PHARMA|BIO(SCI|MED|TECH|LOG|PH)|ENERGY|OIL|PETROLEUM|FINANC|INSURANCE|CAPITAL|DEPOSIT|ACQUISITION|EQUITY|ETF|REIT|GAS|CREDIT|ROYALTY|PARTNERS|REALTY|MINING|GOLD|URANIUM|METALS|RESOURCES|ELECTRIC POWER|\b(?:LTD|NV|S\.?A\.?|PLC|LP|L\.?P\.?|AG|ASA|INCORP CANADA)\b",
    re.IGNORECASE,
)


def slate(registry, previous, old):
    symbols, identifiers, screened, selected = old
    blocked = {r["cik"] for r in previous} | selected | {"0000032604"}
    symbols = symbols | {r["ticker"].encode() for r in previous}
    chosen = {}
    for row in list(json.loads(registry).values())[:4000]:
        cik = str(row["cik_str"]).zfill(10)
        ticker = row["ticker"]
        if (
            cik in blocked
            or int(cik) in identifiers
            or ticker.encode() in symbols
            or not re.fullmatch("[A-Z]{3,4}", ticker)
            or EXCLUDE.search(row["title"])
        ):
            continue
        chosen.setdefault(
            cik,
            {
                "cik": cik,
                "ticker": ticker,
                "strict": ticker.encode() not in screened
                and cik.encode() not in screened,
            },
        )
    return sorted(
        chosen.values(),
        key=lambda r: sha256(("hypogen-r3/v1/" + r["cik"]).encode()).digest(),
    )[:600]


def rebuild(root, repo):
    return slate(
        (root / "tickers.json").read_bytes(),
        read(root / "previous.json"),
        exclude(repo),
    )
