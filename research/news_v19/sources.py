"""As-filed observations, with like-for-like seasonal factors where disclosed."""

import gzip, json, sys
from pathlib import Path
from research.news_v18.sources import panel, days


def extract(path, sector):
    data = json.load(gzip.open(path))
    rows = panel(path)
    facts = data["facts"]["us-gaap"][
        "RevenueFromContractWithCustomerExcludingAssessedTax"
    ]["units"]["USD"]
    for j in range(4, len(rows) - 1):
        r = rows[j]
        then = rows[j - 4]
        matches = [
            a
            for a in facts
            if a["accn"] == r["acc"]
            and a["end"] == then["end"]
            and 75 <= days(a["start"], a["end"]) <= 105
            and a["val"] > 0
        ]
        r["comparison"] = matches[0]["val"] if len(matches) == 1 else then["sales"]
        r["comparable"] = len(matches) == 1
    return dict(
        sector=sector,
        url=f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(data['cik']):010d}.json",
        rows=rows,
    )


def packet(company, i):
    r = company["rows"]

    def norm(x):
        return round(100 * x / r[i]["sales"], 5)

    h = []
    for j in range(i - 4, i + 1):
        q = r[j]
        g = norm(q["sales"] * r[j - 3]["sales"] / q["comparison"])
        h.append([norm(q["sales"]), g, g, norm(q["cost"]), norm(q["metric"])])
    return dict(sector=company["sector"], field="庫存", history=h)


if __name__ == "__main__":
    data = json.loads(Path(__file__).with_name("releases.json").read_text())
    for t, x in data.items():
        if extract(Path(sys.argv[1]) / (t + ".gz"), x["sector"]) != x:
            raise ValueError(t)
    print("verified", len(data), "issuers")
