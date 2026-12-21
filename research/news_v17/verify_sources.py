"""Audit every archived source, including the one outcome-only record."""

from datetime import date
from hashlib import sha256
from pathlib import Path
import re
import sys

from bs4 import BeautifulSoup
from research.news_v16.verify_sources import parse, metric
from .trial import read


def values(t, day, text):
    if (t, day) == ("ZS", "2026-11-23"):
        m = re.search(
            r"Revenue \$ ([\d,]+) \$ [\d,]+ Cost of revenue .*? ([\d,]+) [\d,]+ Gross profit",
            text,
        )
        y, c = [float(v.replace(",", "")) / 1000 for v in m.groups()]
        return [y, c, None, None, None]
    if t == "DOCU":
        text = text.replace(" [1] $", " $")
    return parse(t, text) + [metric(t, text)]


def verify(cache):
    seen = set()
    data = read("releases.json")
    n = 0
    for symbol, company in data.items():
        rows = company["rows"]
        if len(rows) != 14:
            raise ValueError(symbol)
        for a, b in zip(rows, rows[1:]):
            if (
                not 60
                < (date.fromisoformat(b["date"]) - date.fromisoformat(a["date"])).days
                < 130
            ):
                raise ValueError((symbol, "dates", a["date"], b["date"]))
        for row in rows:
            name = symbol + "_" + row["date"] + ".ex"
            raw = (cache / name).read_bytes()
            if sha256(raw).hexdigest() != row["sha256"] or row["url"] in seen:
                raise ValueError(name)
            seen.add(row["url"])
            s = " ".join(BeautifulSoup(raw, "html.parser").get_text(" ").split())
            actual = values(symbol, row["date"], s)
            if actual != [row[k] for k in ("sales", "cost", "lo", "hi", "metric")]:
                raise ValueError((name, actual))
            n += sum(x is not None for x in actual)
    print(len(data), "issuers", len(seen), "unique exhibits", n, "numeric fields")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
