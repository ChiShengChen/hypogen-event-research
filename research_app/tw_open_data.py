"""Monthly revenue and share count of Taiwanese companies, from the official open data tables.

A long brief can size an event only against the company's own sales and shares. The Market Observation
Post System publishes both as two tables for each market: listed, over-the-counter and emerging. Whole
tables are downloaded, so nothing about an event is sent. They hold only the latest month, and a past
event may not use them. A company is added only if its code and its name agree with the official table.
"""

import csv
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
import io
import re
import ssl
from urllib.error import HTTPError
from urllib.request import HTTPSHandler, Request, build_opener

from .filing_discovery import _NoRedirect
from .schema import Document

SITE = "https://mopsfin.twse.com.tw/opendata/"
PROFILE, REVENUE = "t187ap03_{}.csv", "t187ap05_{}.csv"
MARKETS = {"L": "上市", "O": "上櫃", "R": "興櫃"}
SHARES = "已發行普通股數或TDR原股發行股數"
COLUMNS = {PROFILE: ("出表日期", "公司代號", "公司名稱", "公司簡稱", "普通股每股面額", "英文簡稱", SHARES),
           REVENUE: ("出表日期", "資料年月", "公司代號", "產業別", "營業收入-當月營收", "營業收入-上月營收", "營業收入-去年當月營收",
                     "累計營業收入-當月累計營收", "累計營業收入-去年累計營收", "備註")}
LIMIT = 20_000_000
MAX_COMPANIES = 4
TAIPEI = timezone(timedelta(hours=8))

REASONS = {
    "added": "已從公開資訊觀測站加入月營收與已發行股數。",
    "not_found": "公開資料表裡沒有代號與名稱都相符的公司，未加入月營收與股數。",
    "past": "公開資料表只有最新一期，過去的事件不使用。",
    "failed": "讀取公開資訊觀測站失敗，未加入月營收與股數。這不代表公司沒有揭露。",
}
# Written like this a number is a stock code. One that only stands in brackets may as well be a year.
CODE = re.compile(r"(?<!\d)(\d{4})(?:\s*[-.]\s*TWO?|\s+TT)(?![A-Za-z])|(?:TWSE|TPEx|(?:股票|證券|公司|個股|股市)代[號碼])\s*[:：為]?\s*(\d{4})(?!\d)", re.I)
BRACKETS = re.compile(r"[（(\[【]\s*(\d{4})\s*[)）\]】]")


def is_code(ticker):
    return bool(ticker and re.fullmatch(r"\d{4}(?:[.\-]TWO?)?", ticker, re.I))


def _squash(text):
    return re.sub(r"[*＊\s]", "", text).casefold()


def _names(row):
    """The short, full and English short name as people write them: ``世芯`` for 世芯-KY, no 股份有限公司."""
    given = (_squash(row[key]) for key in ("公司簡稱", "公司名稱", "英文簡稱"))
    return [name for text in given if len(name := re.sub(r"[-－](?:ky|創|新|dr).*$|股份有限公司$", "", text)) >= 2]


def table(raw, columns):
    """``{code: row}`` of one official table."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp950")
    rows = csv.DictReader(io.StringIO(text))
    if missing := set(columns) - {name.strip() for name in rows.fieldnames or ()}:
        raise ValueError(f"missing columns: {sorted(missing)}")
    rows = ({k.strip(): (v or "").strip() for k, v in row.items() if isinstance(k, str) and not isinstance(v, list)} for row in rows)
    return {row["公司代號"]: row for row in rows if re.fullmatch(r"\d{4}", row["公司代號"])}


def _day(text):
    """``1151217`` is 17 December of year 115 of the Republic, 2026."""
    return date(int(text[:-4]) + 1911, int(text[-4:-2]), int(text[-2:]))


def _number(text):
    try:
        return Decimal(text.replace(",", ""))
    except InvalidOperation:
        return None


def _money(thousands):
    return f"{thousands / 100_000:,.2f} 億元" if abs(thousands) >= 100_000 else f"{thousands / 10:,.0f} 萬元"


def _change(label, now, before):
    if before is None or before <= 0:
        return ""
    percent = (now / before - 1) * 100
    return f"，{label}{'增' if percent >= 0 else '減'} {abs(percent):,.1f}%"


def _sales(row):
    """The latest month and the year to date, with the comparisons already worked out."""
    year, month = int(row["資料年月"][:-2]) + 1911, int(row["資料年月"][-2:])
    now, last, before, total, total_before = (_number(row[name]) for name in COLUMNS[REVENUE][4:9])
    if now is None:
        return None, ""
    text = f"{year} 年 {month} 月營收 {_money(now)}" + _change("月", now, last) + _change("年", now, before) + "。"
    if month > 1 and total is not None:
        text += f"{year} 年 1 至 {month} 月累計 {_money(total)}" + _change("年", total, total_before) + f"，平均每月 {_money(total / month)}。"
    note = " ".join(row["備註"].split())
    if len(note) > 3:  # "-", "無" and the like say nothing
        text += f"公司說明：{note[:150].rstrip('。')}。"
    return f"{year}-{month:02d}", text


def _stock(row):
    count = _number(row[SHARES])
    if not count or count <= 0:
        return ""
    shown = f"{count / 10**8:,.2f} 億股" if count >= 10**8 else f"{count / 10**4:,.0f} 萬股"
    par = re.sub(r"\s*([\d.]+)\s*元", lambda m: f" {Decimal(m[1]).normalize():f} 元", row["普通股每股面額"])  # 新台幣   10.0000元
    # One 億元 of profit moves a large company's earnings per share by next to nothing.
    scale = next((s for s in (1, 10, 100) if s * 10**8 / count >= Decimal("0.01")), 1000)
    return (f"已發行普通股 {shown}{f'，每股面額{par}' * bool(par)}。以此計算，稅後淨利每變動 {scale} 億元，"
            f"每股盈餘約變動 {float(scale * 10**8 / count):.3g} 元，未扣庫藏股，也未計入稀釋。")


def candidates(ticker, text, proposed):
    """``[(code, name)]`` in order of trust. No name is needed for a code written as one, and None means that
    the text itself must carry the name."""
    given = [(ticker[:4], "")] if is_code(ticker) else []
    given += [(first or second, "") for first, second in CODE.findall(text)]
    given += [(code, None) for code in BRACKETS.findall(text)]
    return list(dict.fromkeys(given + [(row["code"].strip()[:4], row["name"]) for row in proposed]))


def _is_that(code, name, text, companies):
    """Whether a code stands for the company that is meant."""
    if name == "":
        return True
    if name is None:
        text = _squash(text)
        return any((known if known.isascii() else known[:2]) in text for known in _names(companies[code][1]))
    # "世紀" is one company and the start of another's name, so a name that fits several decides nothing.
    name = _squash(name)
    exact = [c for c, (_, row) in companies.items() if name in _names(row)]
    near = exact or [c for c, (_, row) in companies.items() if len(name) >= 2 and any(k in name or name in k for k in _names(row))]
    return near == [code]


def _document(code, market, profile, monthly):
    day, (month, revenue) = _day((monthly or profile)["出表日期"]), _sales(monthly) if monthly else (None, "")
    if not (text := revenue + _stock(profile)):
        return None, None
    published, industry = datetime.combine(day, time(), TAIPEI), f"，{monthly['產業別']}" if monthly and monthly["產業別"] else ""
    tables = f"{'每月營業收入彙總表與' * bool(monthly)}公司基本資料"
    return Document(
        id=f"tw-open-{code}", source=SITE + (REVENUE if monthly else PROFILE).format(market), kind="disclosure", text_format="summary",
        availability_basis="vendor_point_in_time", published_at=published, obtained_at=published,
        paragraphs={"figures": f"{profile['公司簡稱']}（{code}，{MARKETS[market]}{industry}）{text}"
                               f"資料來自公開資訊觀測站的{tables}，{day} 出表，單位由程式換算。"},
    ), {"code": code, "name": profile["公司簡稱"], "market": MARKETS[market], "month": month}


def enrich(event, ticker, proposed, get, *, live):
    """Add one paragraph for each company. Any failure leaves the event as it was, with the reason.

    ``proposed`` are the ``{"code", "name"}`` rows of the first collection. Returns ``(event, None)`` when
    nothing points to a Taiwanese company.
    """
    wanted, problems = candidates(ticker, event.event_text, proposed), []
    # A year in brackets that turns out to be no company is not worth a line to the reader.
    sure = any(name is not None or not 1990 <= int(code) <= 2039 for code, name in wanted)

    def result(status, **extra):
        return {"status": status, "reason": REASONS[status], "companies": [], **extra}

    def tables(name, markets):
        for market in markets:
            try:
                yield market, table(get(SITE + name.format(market)), COLUMNS[name])
            except (OSError, ValueError, KeyError) as exc:
                problems.append(problem(exc))

    if not wanted or not (live or sure):
        return event, None
    if not live:
        return event, result("past")
    companies = {code: (market, row) for market, rows in tables(PROFILE, MARKETS) for code, row in rows.items()}
    codes = list(dict.fromkeys(code for code, name in wanted if code in companies and _is_that(code, name, event.event_text, companies)))[:MAX_COMPANIES]
    if not codes and not sure:
        return event, None
    sales, known, added = dict(tables(REVENUE, dict.fromkeys(companies[code][0] for code in codes))), {doc.id for doc in event.documents}, []
    for code in codes:
        market, profile = companies[code]
        try:
            doc, row = _document(code, market, profile, sales.get(market, {}).get(code))
        except (ValueError, KeyError, ArithmeticError) as exc:
            problems.append(problem(exc))
            continue
        if doc and doc.id not in known and doc.published_at <= event.as_of:
            added.append((doc, row))
    whole = added and all(row["month"] for _, row in added)  # Then a table that failed held nothing that is missing here.
    trouble = {"problem": problems[0]} if problems and not whole else {}
    if not added:
        return event, result("failed" if problems else "not_found", **trouble)
    return (event.model_copy(update={"documents": [*event.documents, *(doc for doc, _ in added)]}),
            result("added", companies=[row for _, row in added], **trouble))


def problem(exc):
    """What stopped the download, in words an analyst can act on."""
    if isinstance(exc, HTTPError):
        return f"公開資訊觀測站沒有回傳檔案（HTTP {exc.code}，{exc.url}）"
    if isinstance(exc, OSError):
        return f"連不到公開資訊觀測站，可能被網路、防火牆或沙箱擋住（{getattr(exc, 'reason', None) or exc}）"
    return f"檔案內容無法解析（{type(exc).__name__}：{exc}）"


def reader():
    """``get(url)`` for the tables.

    Python 3.13 began to refuse certificate roots without a key identifier, and the root behind many
    Taiwanese sites has none. Only that formal check is off here. The chain, the host name and the dates
    are still verified.
    """
    context = ssl.create_default_context()
    context.verify_flags &= ~ssl.VERIFY_X509_STRICT
    opener = build_opener(HTTPSHandler(context=context), _NoRedirect())

    def get(url):
        with opener.open(Request(url, headers={"User-Agent": "hypogen-event-research"}), timeout=30) as response:
            data = response.read(LIMIT + 1)
        if response.status != 200 or not data or len(data) > LIMIT:
            raise ValueError("unexpected response")
        return data

    return get


def main():
    import argparse

    from .schema import Event

    parser = argparse.ArgumentParser(description="Print monthly revenue and share count from Taiwan's open data.")
    parser.add_argument("code", help="for example 2330")
    code = parser.parse_args().code
    if not is_code(code):
        raise SystemExit("請輸入四位數股票代號。")
    event, audit = enrich(Event(event_text=code, as_of=datetime.now(timezone.utc)), code, [], reader(), live=True)
    for doc in event.documents:
        print(doc.source, *doc.paragraphs.values(), sep="\n")
    if audit["status"] != "added" or "problem" in audit:
        raise SystemExit(f"{audit['reason']}{audit.get('problem', '')}")


if __name__ == "__main__":
    main()
