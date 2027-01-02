"""Select first-filed quarterly XBRL facts. Q4 = fiscal year less nine months."""

import gzip, json, sys
from pathlib import Path
from datetime import date
from collections import defaultdict


def days(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def extract(path):
    obj = json.load(gzip.open(path))
    facts = obj["facts"]["us-gaap"]
    tags = [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "GrossProfit",
        "InventoryNet",
    ]
    groups = defaultdict(lambda: defaultdict(dict))
    for key, tag in zip(("sales", "gp", "metric"), tags):
        for e in facts.get(tag, {}).get("units", {}).get("USD", []):
            if (
                e["form"] not in ("10-Q", "10-K")
                or e["fp"] not in ("Q1", "Q2", "Q3", "FY")
                or not 1 <= days(e["end"], e["filed"]) <= 89
            ):
                continue
            groups[e["end"], e["filed"], e["accn"], e["fp"]][key][e.get("start")] = e[
                "val"
            ]
    rows = []
    for (end, filed, acc, fp), g in sorted(groups.items()):
        if not "2022-01-01" <= end <= "2026-07-31":
            continue
        try:
            x = dict(
                end=end,
                date=filed,
                acc=acc,
                fp=fp,
                metric=g["metric"][None],
                url=f"https://www.sec.gov/Archives/edgar/data/{obj['cik']}/{acc.replace('-','')}/{acc}-index.html",
            )
            for name in ("sales", "gp"):

                def get(lo, hi):
                    (pair,) = [
                        (s, v) for s, v in g[name].items() if lo <= days(s, end) <= hi
                    ]
                    return pair

                if fp == "FY":
                    start, value = get(350, 379)
                    prev = rows[-1]
                    if (
                        prev["fp"] != "Q3"
                        or prev["start"] != start
                        or not 76 < days(prev["end"], end) < 106
                    ):
                        raise KeyError
                    x[name] = value - prev["ytd_" + name]
                    x["annual_" + name] = value
                    x["prior_acc"] = prev["acc"]
                    x["prior_date"] = prev["date"]
                    x["prior_" + name] = prev["ytd_" + name]
                else:
                    x[name] = get(75, 105)[1]
                    if fp == "Q3":
                        x["start"], x["ytd_" + name] = get(250, 289)
            x["cost"] = x["sales"] - x["gp"]
            if x["metric"] > 0 and x["sales"] > 0 and x["cost"] > 0:
                rows.append(x)
        except (IndexError, KeyError, ValueError):
            continue
    return rows


def panel(path):
    r = extract(path)
    out = []
    for year in range(2023, 2027):
        for q in range(1, 5):
            if year == 2026 and q > 2:
                break
            (x,) = [
                x
                for x in r
                if x["end"][:4] == str(year) and (int(x["end"][5:7]) - 1) // 3 + 1 == q
            ]
            out.append(x)
    for a, b in zip(out, out[1:]):
        assert 74 < days(a["end"], b["end"]) < 108 and a["date"] < b["date"]
    return out


if __name__ == "__main__":
    data = json.loads(Path(__file__).with_name("releases.json").read_text())
    for t, firm in data.items():
        if panel(Path(sys.argv[1]) / (t + ".gz")) != firm["rows"]:
            raise ValueError(t)
    print("Verified", len(data), "issuers")
