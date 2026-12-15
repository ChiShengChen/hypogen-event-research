"""Capture public IR tables or a licensed multi-issuer CSV into a Hypogen baseline book."""

import argparse
import csv
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
from html.parser import HTMLParser
from io import StringIO
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

import httpx

from .earnings_baseline import Book, Record

PROVIDER = "Tesla IR · sell-side mean"
METRICS = {"EPS - GAAP": "eps", "Total revenues": "revenue", "Gross margin": "gross_margin"}
STATS = ["Average", "Median", "St. Deviation", "# of Inputs"]
LIMIT = 4_000_000
COLUMNS = (
    "issuer",
    "period_end",
    "duration",
    "basis",
    "currency",
    "metric",
    "mean",
    "median",
    "count",
    "published_at",
    "provider",
    "source",
)


def tesla_url(period):
    if not re.fullmatch(r"20[0-9]{2}Q[1-4]", period):
        raise ValueError("財季格式須為 2026Q3")
    ordinal = ("first", "second", "third", "fourth")[int(period[-1]) - 1]
    return f"https://ir.tesla.com/press-release/earnings-consensus-{ordinal}-quarter-{period[:4]}"


def download(period):
    # No user-provided host, query string, cookies, or cross-host redirects.
    with httpx.stream("GET", tesla_url(period), timeout=15, follow_redirects=False) as response:
        response.raise_for_status()
        if response.headers.get("content-type", "").split(";")[0].strip().lower() != "text/html":
            raise ValueError("預期收到 Tesla IR HTML")
        buf = bytearray()
        for chunk in response.iter_bytes(chunk_size=65536):
            if len(buf) + len(chunk) > LIMIT:
                raise ValueError("IR 資料超過大小限制")
            buf.extend(chunk)
    return bytes(buf)


def clean(s):
    return " ".join(s.replace("−", "-").replace("–", "-").split())


class Table(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []
        self.rows = []
        self.row = None
        self.cell = None
        self.skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip = True
        elif tag == "tr":
            self.row = []
        elif tag in ("th", "td") and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if not self.skip:
            self.text.append(data)
            if self.cell is not None:
                self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = False
        elif tag in ("th", "td") and self.cell is not None:
            # Empty cells are retained. A missing statistic must not shift the next column.
            self.row.append(clean("".join(self.cell)))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None
            self.cell = None


def published(day):
    # IR gives the date in the US, not a clock time. Wait through the entire day in Austin.
    return datetime(day.year, day.month, day.day, tzinfo=timezone.utc) + timedelta(days=1, hours=6)


def number(s, metric):
    if metric == "gross_margin":
        if not s.endswith("%"):
            raise ValueError("毛利率須有百分比符號")
        s = s[:-1]
    if not re.fullmatch(r"-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?", s):
        raise ValueError("共識數字格式有誤")
    scale = {"gross_margin": Decimal(".01"), "revenue": 1000000, "eps": 1}[metric]
    return Decimal(s.replace(",", "")) * scale


def point(*, mean, median, count, digest, release_date=None, **kwargs):
    if not re.fullmatch(r"[1-9][0-9]{0,5}", count):
        raise ValueError("共識樣本數須為正整數")
    return Record(
        kind="consensus",
        scope="consolidated",
        low=mean,
        high=mean,
        panel=dict(count=int(count), median=median, sha256=digest, release_date=release_date),
        **kwargs,
    )


def tesla_rows(period, day, periods, header, rows, obtained_at, digest):
    url = tesla_url(period)
    y, q = int(period[:4]), int(period[-1])
    quarter = date(y, q * 3, (31, 30, 30, 31)[q - 1])
    year = y + int(q == 4)
    if not quarter < day <= quarter + timedelta(days=90):
        raise ValueError("IR 日期與季度不符")
    if periods != [f"Q{q}-{y}", str(year)] or header != ["P&L", *STATS, *STATS]:
        raise ValueError("財報期或統計欄位順序有變，停止套用")
    output = []
    for label, metric in METRICS.items():
        matching = [row for row in rows if row and row[0] == label]
        if len(matching) != 1:
            raise ValueError(f"{label} 缺漏或重複")
        row = matching[0]
        if len(row) == 10 and row[5] == "":
            row = row[:5] + row[6:]
        if len(row) != 9 or not all(row):
            raise ValueError("共識欄位不完整")
        for offset, duration, end in ((1, "quarter", quarter), (5, "year", date(year, 12, 31))):
            mean, median, deviation, count = row[offset : offset + 4]
            if number(deviation, metric) < 0:
                raise ValueError("標準差不可為負")
            output.append(
                point(
                    issuer="Tesla",
                    period_end=end,
                    duration=duration,
                    basis="US_GAAP",
                    currency="USD",
                    provider=PROVIDER,
                    source=url,
                    metric=metric,
                    published_at=published(day),
                    release_date=day,
                    obtained_at=obtained_at,
                    mean=number(mean, metric),
                    median=number(median, metric),
                    count=count,
                    digest=digest,
                )
            )
    return output


def tesla_html(raw, period, obtained_at):
    tesla_url(period)
    parser = Table()
    parser.feed(raw.decode("utf-8-sig"))
    parser.close()
    text = clean(" ".join(parser.text))
    title = f"Q{period[-1]} {period[:4]} Earnings Consensus"
    dates = re.findall(re.escape(title) + r"\s+([A-Z][a-z]{2} [0-9]{1,2}, 20[0-9]{2})", text)
    if len(dates) != 1 or "company-compiled" not in text or "Tesla" not in text:
        raise ValueError("找不到唯一的 Tesla IR 共識標題與日期")
    day = datetime.strptime(dates[0], "%b %d, %Y").date()
    indices = [i for i, r in enumerate(parser.rows) if r and r[0] == "P&L"]
    if len(indices) != 1 or indices[0] == 0:
        raise ValueError("找不到唯一的損益表與期間表頭")
    i = indices[0]
    return tesla_rows(
        period,
        day,
        list(filter(None, parser.rows[i - 1])),
        list(filter(None, parser.rows[i])),
        parser.rows[i + 1 :],
        obtained_at,
        sha256(raw).hexdigest(),
    )


def tesla_table(raw, period, obtained_at):
    """Tab-separated copy of the posted IR headline, date, column headings and selected rows."""
    tesla_url(period)
    rows = [
        [clean(x) for x in row]
        for row in csv.reader(StringIO(raw.decode("utf-8-sig")), delimiter="\t", strict=True)
        if row
    ]
    if len(rows) < 5 or rows[0] != [f"Q{period[-1]} {period[:4]} Earnings Consensus"] or len(rows[1]) != 1:
        raise ValueError("請確認表格標題及日期")
    return tesla_rows(
        period,
        datetime.strptime(rows[1][0], "%b %d, %Y").date(),
        list(filter(None, rows[2])),
        list(filter(None, rows[3])),
        rows[4:],
        obtained_at,
        sha256(raw).hexdigest(),
    )


def licensed_csv(raw, obtained_at):
    """Multi-issuer means. Only consolidated, explicitly diluted EPS. Units are already canonical."""
    reader = csv.DictReader(StringIO(raw.decode("utf-8-sig")), strict=True)
    if tuple(reader.fieldnames or ()) != COLUMNS:
        raise ValueError("CSV 共識欄位不符")
    digest = sha256(raw).hexdigest()
    rows = []
    for row in reader:
        if (
            None in row
            or not all(row.values())
            or row["metric"] not in ("diluted_eps", "revenue", "gross_margin")
        ):
            raise ValueError(f"CSV 第 {reader.line_num} 行欄位缺漏或共識口徑不明")
        if row["metric"] == "diluted_eps":
            row["metric"] = "eps"
        rows.append(point(digest=digest, obtained_at=obtained_at, **row))
    return Book(rows=rows).rows


def update_book(path, records):
    previous = Book.model_validate_json(path.read_bytes()).rows if path.exists() else []

    def identity(r):
        return (
            r.issuer,
            r.period_end,
            r.duration,
            r.scope,
            r.basis,
            r.currency,
            r.metric,
            r.provider,
            r.published_at,
        )

    def value(r):
        return (r.low, r.high, r.panel.count if r.panel else None, r.panel.median if r.panel else None)

    seen = {}
    added = []
    for r in previous:
        if r.kind == "consensus":
            seen.setdefault(identity(r), set()).add(value(r))
    for r in records:
        if r.kind != "consensus":
            raise ValueError("只可匯入共識")
        key = identity(r)
        if key in seen:
            if seen[key] != {value(r)}:
                raise ValueError("同一來源版本的共識不同，原檔保留，請人工確認")
            continue
        seen[key] = {value(r)}
        added.append(r)
    if not added:
        return 0
    data = Book(rows=previous + added).model_dump_json(indent=2, exclude_none=True)
    with NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as tmp:
        tmp.write(data + "\n")
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    return len(added)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--book", type=Path, required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--tesla", metavar="YYYYQn")
    source.add_argument("--csv", type=Path)
    saved = parser.add_mutually_exclusive_group()
    saved.add_argument("--html", type=Path, help="Saved Tesla IR page, timestamped on import")
    saved.add_argument("--table", type=Path, help="Selected IR table in TSV format")
    args = parser.parse_args()
    if (args.html or args.table) and not args.tesla:
        parser.error("--html/--table require --tesla")
    path = args.csv or args.html or args.table
    if path and path.resolve() == args.book.resolve():
        parser.error("來源檔和基準檔不可相同")
    try:
        raw = path.read_bytes() if path else download(args.tesla)
    except (ImportError, httpx.HTTPError) as error:
        parser.error(f"Tesla IR 下載失敗 ({type(error).__name__})。可改用 --html 或 --table 匯入已保存的表格")
    captured = datetime.now(timezone.utc)
    reader = tesla_table if args.table else tesla_html
    rows = licensed_csv(raw, captured) if args.csv else reader(raw, args.tesla, captured)
    print(f"{update_book(args.book,rows)} rows added at {captured.isoformat()}")


if __name__ == "__main__":
    main()
