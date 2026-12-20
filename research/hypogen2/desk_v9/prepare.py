"""Join private V6 exports to local snapshots, never sending the portfolio anywhere."""

import csv
import json
import re
import sys
from collections import defaultdict
from datetime import date
from hashlib import sha256
from pathlib import Path

from research.hypogen2.desk_v56.snapshots import finmind
from research_app.analyst_numbers import month_end, quarter
from research_app.tw_earnings import ym

ARCHIVE = {
    "forecasts.csv": "96111a98ccb62eba533c3c735e613bb1b4d92e2f9ccb1460f1551a7c805ac76f",
    "paired_errors.csv": "75c4886c0a986b94d67f9e13cc3c1b1dfed604e915e2f533930f466a089c3fa5",
    "source_manifest.json": "7265bf24ebc0d2bacfb89e93d6c510c356e99877a51a2f634db0d2557ea123bd",
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def dump(path, data):
    path.write_text(
        json.dumps(
            data,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf8",
    )


def number(s):
    v = s.replace(",", "").strip()
    return None if v in {"", "--", "---", "N/A"} else float(v)


def roc(s):
    y, m, d = map(int, re.fullmatch(r"(\d+)[年/](\d+)[月/](\d+)日?", s).groups())
    return date(y + 1911, m, d)


def market(cache, meta):
    bars = {}
    stamps = {}
    events = defaultdict(list)
    receipts = {}
    for index in range(2023 * 12 + 6, 2026 * 12 + 9):
        k = ym(index)
        path = cache / "twse" / (k + ".json")
        data = json.loads(path.read_bytes())
        d = date.fromisoformat(data["date"])
        if (
            data["stat"] != "OK"
            or str(d)[:7] != k
            or data["params"]["date"] != data["date"]
        ):
            raise ValueError(k)
        stamps[k] = str(d)
        (table,) = [
            t
            for t in data["tables"]
            if "收盤價" in t.get("fields", []) and "本益比" in t["fields"]
        ]
        bars[k] = {}
        for arr in table["data"]:
            row = dict(zip(table["fields"], arr, strict=True))
            c = row["證券代號"].strip()
            if c not in meta:
                continue
            if c in bars[k]:
                raise ValueError("duplicate security")
            close = number(row["收盤價"])
            pe = number(row["本益比"])
            if close and close > 0:
                bars[k][c] = (close, pe if pe and pe > 0 else None)
        receipts[
            f"https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={d:%Y%m%d}&type=ALLBUT0999&response=json"
        ] = digest(path)
    for key in ("parfull", "reduceTWTAUU", *(f"rights{y}" for y in range(2023, 2027))):
        path = cache / (key + ".json")
        raw = json.loads(path.read_bytes())
        if key.startswith("rights"):
            year = key[-4:]
            p = {
                "controller": "exRight",
                "action": "TWT49U",
                "startDate": year + "0101",
                "endDate": year + "1231",
            }
        elif key == "reduceTWTAUU":
            p = {
                "controller": "reducation",
                "action": "TWTAUU",
                "startDate": "20230401",
                "endDate": "20260930",
            }
        else:
            p = raw["params"]
        if raw["stat"] != "OK" or not raw["data"] or raw["fields"][1] != "股票代號":
            raise ValueError(key)
        receipts[
            "https://www.twse.com.tw/rwd/zh/{controller}/{action}?startDate={startDate}&endDate={endDate}&response=json".format(
                **p
            )
        ] = digest(path)
        for row in raw["data"]:
            if row[1].strip() in meta:
                cash = key.startswith("rights") and row[6] == "息"
                events[row[1].strip()].append(
                    (roc(row[0]), number(row[5]) if cash else None)
                )
    return bars, stamps, events, receipts


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return [
            r
            for r in csv.DictReader(fh)
            if r["known_months"] == "2" and r["period"] <= "2025Q3"
        ]


def build(archive, cache, out):
    for name, want in ARCHIVE.items():
        if digest(archive / name) != want:
            raise ValueError("wrong V6 snapshot " + name)
    sources = json.loads((archive / "source_manifest.json").read_bytes())
    meta = {c: info for group in sources.values() for c, info in group.items()}
    if len(meta) != sum(map(len, sources.values())):
        raise ValueError("overlapping issuer groups")
    bars, stamps, events, receipts = market(cache, meta)
    rows = records(archive / "forecasts.csv")
    audit = {
        (r["code"], r["period"]): r for r in records(archive / "paired_errors.csv")
    }
    if len(rows) != 915 or len({(r["code"], r["period"]) for r in rows}) != len(rows):
        raise ValueError("archive membership")
    eps = {}
    for c in sorted({r["code"] for r in rows}):
        path = cache / "eps" / (c + ".json")
        raw = finmind(c, path)
        eps[c] = {k: v["EPS"] for k, v in raw.items() if "EPS" in v}
        receipts[
            f"https://api.finmindtrade.com/api/v4/data?dataset=TaiwanStockFinancialStatements&data_id={c}&start_date=2022-01-01"
        ] = digest(path) if path.exists() else None
    features = []
    outcomes = []
    for r in rows:
        c, t = r["code"], r["period"]
        j = int(t[:4]) * 12 + 3 * int(t[-1]) - 1
        m = ym(j)
        if r["assumed_cutoff"] != m + "-20" or not m + "-20" <= stamps[m] <= str(
            month_end(m)
        ):
            raise ValueError("not the frozen clock")

        def window(start, c=c, j=j):
            return [eps[c].get(quarter(j, i)) for i in range(start, start + 4)]

        def quote(i, c=c):
            return bars[ym(i)].get(c, (None, None))

        past = window(-4)
        day = month_end(m)
        end = month_end(ym(j + 12))
        start = month_end(ym(j - 15))
        comparable = not any(start < d <= day and cash is None for d, cash in events[c])
        peers = {
            k: pe
            for k, (_, pe) in bars[m].items()
            if pe and k != c and meta[k]["sector"] == meta[c]["sector"]
        }
        history = {ym(i): quote(i)[1] for i in range(j - 11, j + 1) if quote(i)[1]}
        key = c + "-" + t
        features.append(
            {
                "id": key,
                "code": c,
                "period": t,
                "group": r["group"],
                "name": meta[c]["name"],
                "snapshot": stamps[m],
                "as_of": str(day),
                "past": past,
                "eps_v4": float(r["eps_v4"]),
                "eps_v6": float(r["eps_v6"]),
                "close": quote(j)[0],
                "history_pe": history,
                "peers": peers,
                "comparable": comparable,
            }
        )
        # Ex-post checks only. These are not members of the model packet.
        dirty = any(day < d <= end and cash is None for d, cash in events[c])
        cash = sum(x for d, x in events[c] if day < d <= end and x is not None)
        label = window(0)
        a = audit[c, t]
        ok = a["status"] == "scored" and None not in (label[0], past[0], past[-1])
        if ok:
            ok = all(
                abs(abs(label[0] - v) - float(a["abs_" + k])) < 1e-6
                for k, v in [
                    ("last", past[-1]),
                    ("year", past[0]),
                    ("v4", float(r["eps_v4"])),
                    ("v6", float(r["eps_v6"])),
                ]
            )
        hashed = meta[c].get("hashes", {}).get("json")
        exact = (
            (cache / "eps" / (c + ".json")).exists()
            and digest(cache / "eps" / (c + ".json")) == hashed
            if hashed
            else None
        )
        strict = (
            ok
            and exact is not False
            and a["eps_disagreement"] != "1"
            and a["prior_eps_disagreement"] != "1"
            and a["complete_gm"] == "1"
        )
        outcomes.append(
            {
                "id": key,
                "actual": label,
                "prices": [quote(i)[0] for i in range(j + 1, j + 13)],
                "due": stamps[ym(j + 12)],
                "cash": cash,
                "action": dirty,
                "matched": ok,
                "exact": exact,
                "strict": strict,
            }
        )
    out.mkdir(parents=True, exist_ok=True)
    for name, items in (
        ("inputs", features),
        ("outcomes", outcomes),
        ("receipts", receipts),
    ):
        dump(out / (name + ".json"), items)


if __name__ == "__main__":
    build(*(Path(p) for p in sys.argv[1:]))
