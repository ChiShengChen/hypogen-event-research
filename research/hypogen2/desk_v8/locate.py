"""Locate balance sheet rows in pdftotext -layout snapshots. No forecast input."""

import hashlib
import json
import re
import sys
from pathlib import Path


def parse(text, code, period):
    clean = lambda s: re.sub(r"\s+", "", s).replace("仟", "千").replace("臺", "台")
    if not re.search("股票代[號碼][:：]?" + code, clean(text[:1500])):
        return {}
    out = {}
    year = str(int(period[:4]) - 1911)
    month = int(period[-1]) * 3
    days = {3: 31, 6: 30, 9: 30, 12: 31}
    date = year + "年" + str(month) + "月" + str(days[month]) + "日"
    cn = (
        year.translate(str.maketrans("0123456789", "〇一二三四五六七八九"))
        + "年"
        + {3: "三", 6: "六", 9: "九", 12: "十二"}[month]
        + "月三十"
        + ("一" if days[month] == 31 else "")
        + "日"
    )
    for j, page in enumerate(text.split("\f"), 1):
        head = clean(page[:1000])
        if (
            "合併資產負債表" not in head
            or "新台幣千元" not in head
            or not any(
                d in head
                for d in (
                    date,
                    cn,
                    cn[:4]
                    + "及一一"
                    + ("一" if year == "112" else "二")
                    + "年十二月三十一日"
                    if month == 12
                    else date,
                )
            )
        ):
            continue
        for line in page.splitlines():
            for field, rx in [
                ("inventory", r"^\s*(130X|1310)\s+存\s*貨"),
                ("current_contract", r"\b(2130)\s+合約負債[－–-]流動"),
            ]:
                m = re.search(
                    rx + r"[^0-9\n]{0,65}?(\d{1,3}(?:,\d{3})+)(?![\d,])", line
                )
                if m:
                    out[field] = dict(
                        page=j, account=m[1], amount_k=int(m[2].replace(",", ""))
                    )
    return out


def run(folder, out):
    urls = json.loads((folder / "urls.json").read_text())
    rows = []
    for p in sorted(folder.glob("*.txt")):
        name = p.name[:-4]
        if name.startswith("2002_"):
            code, y, q = name.split("_")
            t = str(1911 + int(y)) + q
            url = urls[name]
        else:
            if name == "fpc":
                name = "202502_1301_AI1.pdf"
            d, code, _ = name.split("_")
            t = d[:4] + "Q" + d[5]
            url = f"https://doc.twse.com.tw/server-java/t57sb01?step=9&kind=A&co_id={code}&filename={name}"
        text = p.read_text()
        rows.append(
            dict(
                code=code,
                period=t,
                url=url,
                sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                order_mentions=len(re.findall(r"訂\s*單", text)),
                **parse(text, code, t),
            )
        )
    print(
        len(rows),
        sum("inventory" in r for r in rows),
        sum("current_contract" in r for r in rows),
    )
    print([(r["code"], r["period"]) for r in rows if "inventory" not in r])
    (out / "sources.json").write_text(json.dumps(rows))


if __name__ == "__main__":
    run(*(Path(s) for s in sys.argv[1:]))
