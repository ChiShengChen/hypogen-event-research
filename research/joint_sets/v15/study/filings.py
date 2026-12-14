"""Optional SEC refresh. The pinned compact panel suffices to reproduce scoring."""

from collections import defaultdict, Counter
from datetime import date
import argparse, json, time, hashlib, urllib.request
from pathlib import Path
from .design import COMPANIES
from .experiment import write

REV = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
)
GROSS = ("GrossProfit", "CostOfRevenue", "CostOfGoodsAndServicesSold")
OP = "OperatingIncomeLoss"
URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{:010d}.json"


def elapsed(x, y):
    return (date.fromisoformat(x) - date.fromisoformat(y)).days


def extract(sym, ci, src):
    doc = json.loads(src)
    assert int(doc["cik"]) == ci
    data = doc["facts"]["us-gaap"]
    files = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
    for tag in (*REV, *GROSS, OP):
        for f in data.get(tag, {}).get("units", {}).get("USD", []):
            if (
                f["form"] != "10-Q"
                or not "start" in f
                or not "2021-01-01" <= f["filed"] <= "2026-12-14"
            ):
                continue
            record = files[f["accn"], f["filed"]]
            if 80 <= elapsed(f["end"], f["start"]) + 1 <= 100:
                record[f["start"], f["end"]][tag].add(f["val"])
    included = []
    exclusions = []
    for (acc, filed), dates in sorted(files.items()):
        base = dict(issuer=sym, accession=acc, filed=filed)

        def reject(reason):
            exclusions.append({**base, "reason": reason})

        now = [d for d in dates if 0 < elapsed(filed, d[1]) <= 90]
        if len(now) != 1:
            reject("current_period_count_" + str(len(now)))
            continue
        cur = now[0]
        if cur[1] < "2021-01-01" or (cur[1] < "2026-01-01" <= filed):
            reject("outside_window")
            continue
        prior = [
            d
            for d in dates
            if 350 <= elapsed(cur[1], d[1]) <= 380
            and 350 <= elapsed(cur[0], d[0]) <= 380
        ]
        if len(prior) != 1:
            reject("comparison_count_" + str(len(prior)))
            continue
        old = prior[0]

        def first(options):
            return next(
                (k for k in options if dates[cur].get(k) and dates[old].get(k)), None
            )

        rev, gross, op = first(REV), first(GROSS), first([OP])
        if not all((rev, gross, op)):
            reject(
                "missing_"
                + "_".join(k for k, v in zip("RGO", (rev, gross, op)) if not v)
            )
            continue
        if any(len(dates[d][k]) != 1 for d in (cur, old) for k in (rev, gross, op)):
            reject("ambiguous_value")
            continue

        def get(d, k):
            return next(iter(dates[d][k]))

        if min(get(cur, rev), get(old, rev)) <= 0:
            reject("nonpositive_revenue")
            continue
        pair = dict(
            **base,
            start=cur[0],
            end=cur[1],
            prev_start=old[0],
            prev_end=old[1],
            revenue_tag=REV.index(rev),
            gross_tag=GROSS.index(gross)
        )
        for d, prefix in [(cur, ""), (old, "prev_")]:
            revenue = get(d, rev)
            g = get(d, gross)
            pair.update(
                {
                    prefix + "R": revenue,
                    prefix + "G": g if gross == "GrossProfit" else revenue - g,
                    prefix + "O": get(d, op),
                }
            )
        included.append(pair)
    counts = Counter(r["end"] for r in included)
    panel = []
    for r in included:
        if counts[r["end"]] == 1:
            panel.append(r)
        else:
            exclusions.append(
                dict(
                    issuer=sym,
                    accession=r["accession"],
                    filed=r["filed"],
                    reason="duplicate_period",
                )
            )
    return panel, exclusions


def create(folder):
    rows, skips, sources = [], [], []
    folder.mkdir(exist_ok=True, parents=True)
    for sym, cik in COMPANIES.items():
        file = folder / (sym + ".json")
        url = URL.format(cik)
        if not file.exists():
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Hypogen academic replication github.com/ChiShengChen/hypogen-event-research"
                },
            )
            with urllib.request.urlopen(req, timeout=45) as stream:
                file.write_bytes(stream.read())
            time.sleep(0.4)
        source = file.read_bytes()
        cases, rejected = extract(sym, cik, source)
        rows.extend(cases)
        skips.extend(rejected)
        sources.append(
            dict(
                issuer=sym,
                cik=cik,
                url=url,
                sha256=hashlib.sha256(source).hexdigest(),
                train=sum(r["end"] < "2026" for r in cases),
                test=sum(r["end"] >= "2026" for r in cases),
                rejected=len(rejected),
            )
        )
    write("panel", rows)
    write("exclusions", skips)
    write("sources", sources)
    print(len(rows), len(skips), Counter(r["reason"] for r in skips))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    create(p.parse_args().folder)
