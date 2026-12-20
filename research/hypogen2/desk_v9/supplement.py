"""Separate sensitivity panel. Never fill gaps inside a primary issuer with alternate EPS."""

import json
import re
import sys
from collections import Counter
from html import unescape
from pathlib import Path

from research_app.analyst_numbers import quarter

from ..desk_v56.snapshots import finmind
from .prepare import digest, dump, records


def earnings(path, code):
    text = path.read_text(encoding="utf8")
    if not re.search(r"<title>[^<]*\(" + code + r"\)季損益表", text):
        raise ValueError("wrong issuer or report")
    data = {}
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", text, re.IGNORECASE | re.DOTALL):
        cells = [
            unescape(re.sub("<[^>]+>", "", cell)).strip()
            for cell in re.findall(
                r"<td\b[^>]*>(.*?)</td>", row, re.IGNORECASE | re.DOTALL
            )
        ]
        if not cells:
            continue
        key = re.fullmatch(r"(\d{3})年0([1234])季", cells[0])
        if not key:
            continue
        if len(cells) != 7 or f"kind={code}&y={key[1]}0{key[2]}" not in row:
            raise ValueError("unexpected quarter layout")
        period = f"{int(key[1]) + 1911}Q{key[2]}"
        if period in data:
            raise ValueError("duplicate quarter")
        if re.fullmatch(r"-?\d+(\.\d+)?", cells[-1]):
            data[period] = float(cells[-1])
    return data


def filing(path, code):
    """Read the Apr–Jun basic EPS tag, excluding YTD, diluted and continuing operations."""
    text = path.read_bytes().decode("cp950", "replace")
    if not re.search(r"<title>\s*" + code + r" 2025Q2 Financial report</title>", text):
        raise ValueError("unexpected filing")
    result = {}
    for attrs, val in re.findall(
        r"<ix:nonFraction\b([^>]*)>(.*?)</ix:nonFraction>", text, re.DOTALL
    ):
        a = dict(re.findall(r'(\w+)="([^"]+)"', attrs))
        if (
            a.get("name") != "ifrs-full:BasicEarningsLossPerShare"
            or a.get("unitRef") != "EarningsPerShare"
        ):
            continue
        for y in (2024, 2025):
            if (
                a.get("contextRef") == f"From{y}0401To{y}0630"
                and a.get("scale", "0") == "0"
            ):
                num = float(val.replace(",", "")) * (-1 if a.get("sign") == "-" else 1)
                key = f"{y}Q2"
                if key in result and result[key] != num:
                    raise ValueError("conflicting XBRL EPS")
                result[key] = num
    return result


def extend(archive, cache, primary, out):
    x, y, receipts = [
        json.loads((primary / (k + ".json")).read_bytes())
        for k in ("inputs", "outcomes", "receipts")
    ]
    check = {
        (r["code"], r["period"]): r for r in records(archive / "paired_errors.csv")
    }
    aux = {}
    cross = Counter()
    for f in sorted((cache / "wearn").glob("*.html")):
        c = f.stem
        aux[c] = earnings(f, c)
        receipts["https://stock.wearn.com/income.asp?kind=" + c] = digest(f)
        raw = finmind(c, cache / "eps" / (c + ".json"))
        if raw:
            cross["issuers"] += 1
            for t, v in raw.items():
                if "2024Q2" <= t <= "2026Q2" and "EPS" in v and t in aux[c]:
                    cross["quarters"] += 1
                    cross["same"] += int(abs(v["EPS"] - aux[c][t]) < 1e-8)
    mismatch = set()
    for f in sorted((cache / "mops").glob("*.html")):
        c = f.stem
        receipts[
            f"https://mopsov.twse.com.tw/server-java/t164sb01?step=1&CO_ID={c}&SYEAR=2025&SSEASON=2&REPORT_ID=C"
        ] = digest(f)
        reported = filing(f, c)
        if reported and c in aux:
            cross["filings"] += 1
            for t, z in reported.items():
                if t in aux[c]:
                    cross["filing_quarters"] += 1
                    cross["filing_same"] += int(abs(z - aux[c][t]) < 1e-8)
                    if abs(z - aux[c][t]) >= 1e-8:
                        mismatch.add(c)
                else:
                    cross["filing_missing"] += 1
    for r, o in zip(x, y, strict=True):
        c, t = r["code"], r["period"]
        if (cache / "eps" / (c + ".json")).exists():
            r["source"] = "FinMind"
            continue
        if c not in aux:
            r["source"] = "missing"
            continue
        if r["group"] != "C" or any(v is not None for v in r["past"] + o["actual"]):
            raise ValueError("do not overwrite primary rows")
        r["source"] = "Wearn"
        j = int(t[:4]) * 12 + 3 * int(t[-1]) - 1
        a = check[c, t]
        both = [aux[c].get(quarter(j, i)) for i in range(-4, 4)]
        r["past"], o["actual"] = both[:4], both[4:]
        v = both[4]
        o["matched"] = (
            a["status"] == "scored"
            and None not in both
            and all(
                abs(abs(v - b) - float(a["abs_" + k])) < 1e-6
                for k, b in [
                    ("last", both[3]),
                    ("year", both[0]),
                    ("v4", r["eps_v4"]),
                    ("v6", r["eps_v6"]),
                ]
            )
        )
        if c in mismatch:
            cross["conflict_cases"] += 1
            if not r["comparable"]:
                cross["conflict_already_excluded"] += 1
        o["strict"] = o["matched"] and a["complete_gm"] == "1" and c not in mismatch
    out.mkdir(parents=True, exist_ok=True)
    for k, items in (
        ("inputs", x),
        ("outcomes", y),
        ("receipts", receipts),
        ("overlap", cross),
    ):
        dump(out / (k + ".json"), items)


if __name__ == "__main__":
    extend(*(Path(k) for k in sys.argv[1:]))
