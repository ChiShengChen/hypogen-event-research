"""Select the new cohort using the frozen registry and previous slates alone."""

import re
from hashlib import sha256

from research.hypogen2.reasoning_r2.sources import digest, read
from research.hypogen2.reasoning_r3.cohort import EXCLUDE

LOCKS = {
    "previous.json": "da0843208163c0430247796a11e82a89dfff02bc49614890bcf9615d1361b7da",
    "r3audit.json": "daa15f2f836e7bc60afa64ffc221aebe1121d0020977dfac488b01a6d8ee8c24",
    "tickers.json": "2a5e7e8797be9854d9a20196630d5dbaa9be13fbfdb194aa064b095bca02192c",
}
LOCKS["r4audit.json"] = (
    "df724ee7c1d741dbdcb1113fbbd4fc6ecd7467dd2104a60c2d566fd99051c247"
)
LOCKS["r5audit.json"] = (
    "7a4e801a8645c92cbad32378c79ec51b94598c80eefa29c45998e2eef50ec610"
)
N = 300


def roster(root):
    for name, expected in LOCKS.items():
        if digest((root / name).read_bytes()) != expected:
            raise ValueError(f"wrong registry or screening file {name}")
    prior = (
        read(root / "previous.json")
        + read(root / "r3audit.json")
        + read(root / "r4audit.json")
        + read(root / "r5audit.json")
    )
    blocked = {r["cik"] for r in prior} | {"0000032604"}
    names = {r["ticker"] for r in prior}
    eligible = {}
    for row in list(read(root / "tickers.json").values())[:3500]:
        c = str(row["cik_str"]).zfill(10)
        t = row["ticker"]
        if c in blocked or t in names or not re.fullmatch("[A-Z]{2,4}", t):
            continue
        if EXCLUDE.search(row["title"]) or not re.search(
            r"\b(INC|CORP|COMPANY|CO|HOLDINGS)\b", row["title"], re.IGNORECASE
        ):
            continue
        eligible.setdefault(c, {"cik": c, "ticker": t})
    if len(eligible) < N:
        raise ValueError("too few eligible issuers")
    return [
        eligible[c]
        for c in sorted(
            eligible, key=lambda c: sha256(("hypogen-r6/v1/" + c).encode()).digest()
        )[:N]
    ]
