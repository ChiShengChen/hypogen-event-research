"""Convert local archived files to two distinct panels. No network at evaluation."""

import json
import re
import subprocess
from collections import defaultdict
from hashlib import sha256
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def digest(p):
    return sha256(p.read_bytes()).hexdigest() if p.is_file() else None


def monthly(code, path):
    if not path.is_file() or not path.read_bytes().startswith(b"%PDF"):
        return {}
    text = subprocess.run(
        ["pdftotext", "-layout", str(path), "-"], capture_output=True, check=True
    ).stdout.decode()
    if not re.search(r"股票代號\s*[:：]\s*" + code + r"\b", text):
        return {}
    if "月營收" not in text:
        return {}
    block = text.split("月營收", 1)[1].split("本益比")[0].split("\f")[0]
    out = {}
    for y, m, v in re.findall(r"(20\d\d)/(\d\d)\s+([\d,]+)", block):
        n = int(v.replace(",", ""))
        if n % 1000:
            continue
        out[y + "-" + m] = n // 1000
    return out


def broker(code, path):
    if not path.is_file():
        return {}
    text = path.read_bytes().decode("cp950", "replace")
    if f"({code})" not in text or "單位：百萬" not in text:
        return {}
    table = {}
    for line in text.split("</div>"):
        cells = [
            unescape(u).strip().replace(",", "")
            for u in re.findall(r"<span[^>]*table-cell[^>]*>([^<]*)</span>", line)
        ]
        if len(cells) > 1:
            table[cells[0]] = cells[1:]
    out = {}
    for i, t in enumerate(table.get("期別", [])):
        if not re.fullmatch(r"20\d\d\.[1234]Q", t):
            continue
        try:
            if table["種類"][i] != "合併":
                continue
            out[t[:4] + "Q" + t[5]] = [
                float(table[k][i])
                for k in (
                    "營業收入淨額",
                    "歸屬母公司淨利（損）",
                    "每股盈餘",
                    "加權平均股數",
                    "發放特別股股息",
                )
            ]
        except (KeyError, ValueError, IndexError):
            continue
    return out


def finmind(code, path):
    if not path.is_file():
        return {}
    try:
        obj = load(path)
    except (ValueError, UnicodeError):
        return {}
    if obj.get("status") != 200:
        return {}
    cols = defaultdict(dict)
    for item in obj["data"]:
        if item["stock_id"] != code:
            raise ValueError("mixed ticker")
        d = item["date"]
        if d[5:] not in ("03-31", "06-30", "09-30", "12-31"):
            continue
        k = item["type"]
        if k == "EPS" and "基本每股" not in item["origin_name"]:
            continue
        row = cols[d[:4] + "Q" + str(int(d[5:7]) // 3)]
        x = item["value"] if k == "EPS" else item["value"] / 1e6
        if k in row and row[k] != x:
            raise ValueError("duplicate field")
        row[k] = x
    return dict(cols)


def normalize_d(code, info, folder):
    paths = {e: folder / (code + "." + e) for e in ("json", "html", "pdf")}
    f = finmind(code, paths["json"])
    b = broker(code, paths["html"])
    m = monthly(code, paths["pdf"])
    quarters = {}
    reasons = {}
    shares = {}
    discrepancies = {}
    for t, r in f.items():
        try:
            rev, g, op, net, eps = [
                r[x]
                for x in (
                    "Revenue",
                    "GrossProfit",
                    "OperatingIncome",
                    "EquityAttributableToOwnersOfParent",
                    "EPS",
                )
            ]
        except KeyError:
            reasons[t] = "incomplete_statement"
            continue
        if (
            "IncomeAfterTaxes" in r
            and abs(net + r.get("NoncontrollingInterests", 0) - r["IncomeAfterTaxes"])
            > 0.0020001
        ):
            reasons[t] = "owner_mismatch"
            continue
        if t in b:
            sales, owner, basic, count, pref = b[t]
            if pref != 0:
                reasons[t] = "preferred"
                continue
            if (
                abs(sales - rev) <= 0.500001
                and abs(owner - net) <= 0.500001
                and abs(basic - eps) < 1e-6
                and count > 0
                and abs(net / count - eps) <= 0.011
            ):
                shares[t] = count
            else:
                discrepancies[t] = "broker_eps" if abs(basic - eps) > 1e-6 else "other"
        quarters[t] = [rev, g, op, net, eps]
    return dict(
        **info,
        monthly=f"https://www.twse.com.tw/pdf/ch/{code}_ch.pdf",
        quarterly=f"https://api.finmindtrade.com/api/v4/data?dataset=TaiwanStockFinancialStatements&data_id={code}&start_date=2022-01-01",
        verification=f"https://fubon-ebrokerdj.fbs.com.tw/z/zc/zcq/zcq_{code}.djhtm",
        m=m,
        quarters=quarters,
        shares=shares,
        reasons=reasons,
        discrepancies=discrepancies,
        hashes={e: digest(p) for e, p in paths.items()},
        broker_rows=len(b),
    )


def normalize_c(raw):
    reasons = {}
    quarters = {}
    shares = {}
    for t, (r, g, op, net, eps, count, pref, total, nci) in raw["q"].items():
        if pref:
            reasons[t] = "preferred"
            continue
        if abs(net + nci - total) > 1:
            reasons[t] = "owner_mismatch"
            continue
        if t not in raw["i"]:
            reasons[t] = "missing_crosscheck"
            continue
        amt = raw["i"][t]
        if any(
            abs(x - y / 1000) > 0.500001
            for x, y in zip([r, g, op, total], [*amt[:3], amt[-1]], strict=True)
        ):
            reasons[t] = "crosscheck_failed"
            continue
        if count > 0 and abs(net / count - eps) <= 0.011:
            shares[t] = count
        quarters[t] = [amt[0] / 1000, amt[1] / 1000, amt[2] / 1000, net, eps]
    return {
        k: raw[k]
        for k in ("name", "sector", "monthly", "quarterly", "verification", "m")
    } | {
        "quarters": quarters,
        "shares": shares,
        "reasons": reasons,
        "discrepancies": {},
        "labels": {t: q[4] for t, q in raw["q"].items()},
    }


def panels(path):
    selection = load(ROOT / "sample.json")
    if (
        digest(path / "external.jsonl")
        != "f28ce8ce58ca08ffe2214019b0e6aed3606e0ec2918b216b26f26c4aa996ad29"
    ):
        raise ValueError("unexpected C panel")
    old = dict(map(json.loads, (path / "external.jsonl").read_text().splitlines()))
    from research.hypogen2.analyst_v3.replay import SECTORS

    rejected = set(load(ROOT.parent / "analyst_v3" / "sources.json")) | set(SECTORS)
    if set(old) & set(selection) or (set(old) | set(selection)) & rejected:
        raise ValueError("issuer overlap")
    return {
        "C": {c: normalize_c(d) for c, d in old.items()},
        "D": {c: normalize_d(c, d, path / "extra") for c, d in selection.items()},
    }
