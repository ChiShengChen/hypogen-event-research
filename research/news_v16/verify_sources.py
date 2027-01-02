"""Replay values from the exact archived earnings exhibits linked in releases.json."""

from datetime import date
from hashlib import sha256
from pathlib import Path
import re
import sys

from bs4 import BeautifulSoup
from .trial import read


def num(x):
    return float(x.replace(",", ""))


def parse(t, s):
    def pick(p):
        a = re.search(p, s, re.I)
        if not a:
            raise ValueError(p[:18])
        return [num(x) for x in a.groups()]

    n = r"([0-9,]+(?:\.\d+)?)"
    if t == "ABNB":
        a = pick(
            r"Revenue \$ ?[\d,]+ \$ ?"
            + n
            + r".{0,44}?Costs and expenses: Cost of revenue [\d,]+ "
            + n
        )
        y, c = a
    elif t == "KLAC":
        (y,) = pick(r"Total revenues \$ " + n + r" \$ [\d,]+")
        (c,) = pick(r"Costs of revenues " + n + " ")
    elif t in ["QCOM"]:
        (y,) = pick(
            r"(?:Total )?Revenues? (?:\$ )?"
            + n
            + r" .{0,60}?Costs and expenses: Cost of revenues? "
        )
        (c,) = pick(r"Costs and expenses: Cost of revenues? " + n)
    else:
        start = {
            "EBAY": r"Net revenues \$ ",
            "NTAP": r"Net revenues ",
            "INTC": r"Net revenue \$ ",
            "SANM": r"Net sales \$ ",
            "TER": r"Net revenues \$ ",
            "MRVL": r"Net revenue \$ ",
        }.get(t, r"(?:Total )?revenues? (?:\$ )?")
        y, g = pick(
            start
            + n
            + r" (?:\$ )?[\d,.]+ (?:[\d,. $]{0,75})?Cost of .{0,310}?(?:Gross profit|Gross margin) "
            + n
            + " "
        )
        c = y - g
    div = 1000 if t in "DOCU ZM ZS MDB CRWD KLAC TER SANM ENPH".split() else 1
    y, c = y / div, c / div
    if not 0 < c < y:
        raise ValueError("cost")
    if t == "KLAC":
        m, b = pick(
            r"total revenues (?:is|are) expected.{0,28}?\$"
            + n
            + r" billion \+/- \$"
            + n
            + " million"
        )
        lo, hi = m * 1000 - b, m * 1000 + b
    elif t == "MRVL":
        m, b = pick(r"net revenue \$" + n + r" \+/- " + n + "%")
        lo, hi = m * (1 - b / 100), m * (1 + b / 100)
    else:
        p = (
            r"revenues?(?: of|:| in the range of| guidance of| to be within a range of| \(millions\)| is expected to be between| are expected to be in the range of:| to be in the range of| between| is expected to be in the range of)? \$ ?"
            + n
            + r"(?: billion| million|B)? *(?:to|and|-|–) *\$? ?"
            + n
        )
        ab = [(num(a), num(b)) for a, b in re.findall(p, s, re.I)]
        ab = [
            (a * z, b * z)
            for a, b in ab
            for z in [1, 1000]
            if 0.40 * y < a * z < 1.55 * y and a <= b < 1.5 * a
        ]
        if not ab and t == "ZM":
            (a,) = pick(
                r"Total revenue is expected to be approximately \$" + n + " billion"
            )
            ab = [(a * 1000, a * 1000)]
        if not ab:
            raise ValueError("guide " + str(round(y, 2)))
        lo, hi = ab[0]
    return [round(x, 5) for x in [y, c, lo, hi]]


def metric(t, s):
    pat = "Inventories(?:, net)?"
    if t in "CRM OKTA MDB CRWD PANW ZS".split():
        pat = "(?:Deferred|Unearned) revenue"
    if t == "PANW":
        pat = r"(?<!acquired )Deferred revenue"
    if t in ["DOCU", "ZM", "INTC"]:
        pat = "Accounts receivable, net"
    if t == "ENPH":
        pat = "Inventory"
    if t in ["EBAY", "ABNB"]:
        pat = r"Sales and marketing \(1\)"
    m = re.search(pat + r" ([\d,.]+) ([\d,.]+)", s, re.I)
    if not m:
        raise ValueError("metric")
    return num(m[2 if t == "ABNB" else 1]) / (
        1000 if t in "DOCU ZM ZS MDB CRWD KLAC TER SANM ENPH".split() else 1
    )


def verify(cache):
    data = read("releases.json")
    seen = set()
    for symbol, company in data.items():
        rows = company["rows"]
        if len(rows) != 10:
            raise ValueError(symbol)
        for a, b in zip(rows, rows[1:]):
            if (
                not 60
                < (date.fromisoformat(b["date"]) - date.fromisoformat(a["date"])).days
                < 130
            ):
                raise ValueError((symbol, "dates"))
        for row in rows:
            name = symbol + "_" + row["date"] + ".ex"
            raw = (cache / name).read_bytes()
            if sha256(raw).hexdigest() != row["sha256"] or row["url"] in seen:
                raise ValueError(name)
            seen.add(row["url"])
            s = " ".join(BeautifulSoup(raw, "html.parser").get_text(" ").split())
            actual = parse(symbol, s) + [metric(symbol, s)]
            if actual != [row[k] for k in ("sales", "cost", "lo", "hi", "metric")]:
                raise ValueError((name, actual))
    print(
        len(data),
        "issuers",
        len(seen),
        "unique exhibits",
        len(seen) * 5,
        "numeric fields",
    )


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
