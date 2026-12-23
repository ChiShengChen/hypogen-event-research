"""Revenue, margins, earnings and share count of Taiwanese companies, from the official open data tables.

A long brief can size an event only against the company's own sales, margins and shares. The Market
Observation Post System publishes them in tables for each market: listed, over-the-counter and emerging.
Whole tables are downloaded, so nothing about an event is sent. They hold only the latest month and the
latest report, and a past event may not use them. A company is added only if its code and its name agree
with the official table.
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
PROFILE, REVENUE, INCOME = "t187ap03_{}.csv", "t187ap05_{}.csv", "t187ap06_{}_ci.csv"
# INCOME leaves out banks, insurers and mixed groups. These two have them in short form, but not the emerging market.
SUMMARY, MARGINS = "t187ap14_{}.csv", "t187ap17_{}.csv"
MARKETS = {"L": "上市", "O": "上櫃", "R": "興櫃"}
SHARES = "已發行普通股數或TDR原股發行股數"
STATEMENT = {"sales": "營業收入", "gross": "營業毛利(毛損)淨額", "costs": "營業費用", "operating": "營業利益(損失)", "other": "營業外收入及支出",
             "pretax": "稅前淨利(淨損)", "tax": "所得稅費用(利益)", "parent": "淨利(淨損)歸屬於母公司業主", "net": "本期淨利(淨損)", "eps": "基本每股盈餘(元)"}
SHORT = {"sales": "營業收入", "operating": "營業利益", "other": "營業外收入及支出", "net": "稅後淨利", "eps": "基本每股盈餘(元)"}
GROSS_MARGIN = "毛利率(%)(營業毛利)/(營業收入)"
REPORT = ("出表日期", "年度", "季別", "公司代號")
COLUMNS = {PROFILE: ("出表日期", "公司代號", "公司名稱", "公司簡稱", "普通股每股面額", "英文簡稱", SHARES),
           REVENUE: ("出表日期", "資料年月", "公司代號", "產業別", "營業收入-當月營收", "營業收入-上月營收", "營業收入-去年當月營收",
                     "累計營業收入-當月累計營收", "累計營業收入-去年累計營收", "備註"),
           INCOME: (*REPORT, *STATEMENT.values()), SUMMARY: (*REPORT, "產業別", *SHORT.values()), MARGINS: (*REPORT, GROSS_MARGIN)}
PERIODS = {"1": ("第一季", 3), "2": ("上半年", 6), "3": ("前三季", 9), "4": ("全年", 12)}
LIMIT = 20_000_000
MAX_COMPANIES = 4
TAIPEI = timezone(timedelta(hours=8))

REASONS = {
    "added": "已從公開資訊觀測站加入月營收、股數與最近一期損益。",
    "not_found": "公開資料表裡沒有代號與名稱都相符的公司，未加入營收、股數與損益。",
    "past": "公開資料表只有最新一期，過去的事件不使用。",
    "failed": "讀取公開資訊觀測站失敗，未加入營收、股數與損益。這不代表公司沒有揭露。",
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


def _column(name):
    """Some tables write their column names with full-width brackets."""
    return name.strip().replace("（", "(").replace("）", ")")


def table(raw, columns):
    """``{code: row}`` of one official table."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp950")
    rows = csv.DictReader(io.StringIO(text))
    if missing := set(columns) - {_column(name) for name in rows.fieldnames or ()}:
        raise ValueError(f"missing columns: {sorted(missing)}")
    rows = ({_column(k): (v or "").strip() for k, v in row.items() if isinstance(k, str) and not isinstance(v, list)} for row in rows)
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


def _figures(full, short, margins):
    """The latest report in thousands, from the full statement or else from the two short tables."""
    if full:
        return {key: _number(full[name]) for key, name in STATEMENT.items()}
    found = dict.fromkeys(STATEMENT) | {key: _number(short[name]) for key, name in SHORT.items()}
    margin = _number(margins[GROSS_MARGIN]) if margins else None
    if margin is not None and found["sales"] is not None:
        found["gross"] = found["sales"] * margin / 100
    if found["operating"] is not None and found["other"] is not None:
        found["pretax"] = found["operating"] + found["other"]
    return found


def _earnings(row, found, monthly):
    """The year so far as amounts, margins and per share, and how sales have gone on since."""
    year, (period, months) = int(row["年度"]) + 1911, PERIODS[row["季別"]]
    sales, net, parent = found["sales"], found["net"], found["parent"]
    if sales is None and found["eps"] is None:
        return ""

    def line(label, key, ratio="占營收"):
        if found[key] is None:
            return []
        return [f"{label} {_money(found[key])}" + (f"（{ratio} {found[key] / sales * 100:,.1f}%）" if sales and sales > 0 else "")]

    # For a bank or an insurer the short table gives net revenue here, and there is no gross margin.
    parts = [f"{'淨收益' if row.get('產業別') == '金融保險業' else '營業收入'} {_money(sales)}"] if sales is not None else []
    parts += line("營業毛利", "gross", "毛利率") + line("營業費用", "costs") + line("營業利益", "operating", "營業利益率")
    parts += line("營業外收支", "other") + line("稅前淨利", "pretax")
    if found["tax"] is not None and found["pretax"] and found["pretax"] > 0:
        parts.append(f"所得稅占稅前淨利 {found['tax'] / found['pretax'] * 100:,.1f}%")
    parts += line("歸屬母公司淨利", "parent") or line("稅後淨利", "net")
    if parent is not None and net and net > 0 and (others := 1 - parent / net) >= Decimal("0.05"):
        parts.append(f"稅後淨利有 {others * 100:,.1f}% 屬於子公司的其他股東")
    if found["eps"] is not None:
        parts.append(f"基本每股盈餘 {found['eps']} 元")
    text = f"{year} 年{period}損益{f'，年初到 {months} 月底的累計數' * (months > 3)}：{'，'.join(parts)}。"
    if monthly and found["gross"] is not None and sales and sales > 0:
        text += _pace(monthly, year, months, period, sales / months)
    return text + f"這份資料沒有{'單季，也沒有' * (months > 3)}去年同期的數字。"


def _pace(monthly, year, months, period, average):
    """Monthly sales since the report against the average month within it."""
    since = (int(monthly["資料年月"][:-2]) + 1911 - year) * 12 + int(monthly["資料年月"][-2:]) - months
    now, last = (_number(monthly[name]) for name in COLUMNS[REVENUE][4:6])
    if since < 1 or now is None or since > 1 and last is None:
        return ""
    label, recent = ("之後一個月的營收", now) if since == 1 else ("最近兩個月平均每月營收", (now + last) / 2)
    percent = (recent / average - 1) * 100
    return f"{label} {_money(recent)}，比{period}的月均 {_money(average)}{'高' if percent >= 0 else '低'} {abs(percent):,.1f}%。"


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


def _address(name, market):
    return SITE + name.format("U" if name == INCOME and market == "R" else market)  # Here the emerging market has another letter.


def _documents(code, market, profile, monthly, full, short, margins, note):
    """One paragraph on sales and shares, one on the latest report, and the row for the page."""
    industry = f"，{monthly['產業別']}" if monthly and monthly["產業別"] else ""

    def document(kind, name, text, tables, day):
        published = datetime.combine(day, time(), TAIPEI)
        return Document(
            id=f"tw-{kind}-{code}", source=_address(name, market), kind="disclosure", text_format="summary",
            availability_basis="vendor_point_in_time", published_at=published, obtained_at=published,
            paragraphs={"figures": f"{profile['公司簡稱']}（{code}，{MARKETS[market]}{industry}）{text}"
                                   f"資料來自公開資訊觀測站的{tables}，{day} 出表，單位由程式換算。"})

    docs, period, (month, revenue) = [], None, _sales(monthly) if monthly else (None, "")
    if text := revenue + _stock(profile):
        docs.append(document("open", REVENUE if monthly else PROFILE, text + note, "每月營業收入彙總表與" * bool(monthly) + "公司基本資料", _day((monthly or profile)["出表日期"])))
    if report := full or short:
        if margins and any(margins[key] != report[key] for key in ("年度", "季別")):
            margins = None
        if text := _earnings(report, _figures(full, short, margins), monthly):
            days = [_day(row["出表日期"]) for row in (report, None if full else margins) if row]
            docs.append(document("income", INCOME if full else SUMMARY, text, "綜合損益表" if full else "每股盈餘統計" + "與營益分析表" * bool(margins), max(days)))
            period = f"{int(report['年度']) + 1911} 年{PERIODS[report['季別']][0]}"
    return docs, {"code": code, "name": profile["公司簡稱"], "market": MARKETS[market], "month": month, "period": period}


def enrich(event, ticker, proposed, get, *, live):
    """Add what the tables say about each company. Any failure leaves the event as it was, with the reason.

    ``proposed`` are the ``{"code", "name"}`` rows of the first collection. Returns ``(event, None)`` when
    nothing points to a Taiwanese company.
    """
    wanted, failed = candidates(ticker, event.event_text, proposed), {}
    # A year in brackets that turns out to be no company is not worth a line to the reader.
    sure = any(name is not None or not 1990 <= int(code) <= 2039 for code, name in wanted)

    def result(status, **extra):
        return {"status": status, "reason": REASONS[status], "companies": [], **extra}

    def read(name, markets):
        """``{market: {code: row}}`` of one table. A file that cannot be read is noted in ``failed``."""
        rows = {}
        for market in dict.fromkeys(markets):
            try:
                rows[market] = table(get(_address(name, market)), COLUMNS[name])
            except (OSError, ValueError, KeyError) as exc:
                failed[name, market] = problem(exc)
        return rows

    if not wanted or not (live or sure):
        return event, None
    if not live:
        return event, result("past")
    companies = {code: (market, row) for market, rows in read(PROFILE, MARKETS).items() for code, row in rows.items()}
    codes = list(dict.fromkeys(code for code, name in wanted if code in companies and _is_that(code, name, event.event_text, companies)))[:MAX_COMPANIES]
    if not codes and not sure:
        return event, None
    where = {code: companies[code][0] for code in codes}
    sales, full = read(REVENUE, where.values()), read(INCOME, where.values())
    others = [market for code, market in where.items() if market != "R" and code not in full.get(market, {})]
    short, margins = read(SUMMARY, others), read(MARGINS, others)
    known, docs, rows, lost = {doc.id for doc in event.documents}, [], [], []
    for code, market in where.items():
        # Most emerging companies report twice a year, so the latest table lacks them for months.
        absent = market == "R" and market in full and code not in full[market]
        note = "最近一期損益表沒有這家公司；興櫃公司只須公布半年報與年報。" * absent
        try:
            made, row = _documents(code, market, companies[code][1], *(found.get(market, {}).get(code) for found in (sales, full, short, margins)), note)
        except (ValueError, KeyError, ArithmeticError) as exc:
            lost.append(problem(exc))
            continue
        made = [doc for doc in made if doc.id not in known and doc.published_at <= event.as_of]
        if made:
            docs += made
            rows.append(row)
            lost += [failed[name, market] for name, got in ((REVENUE, row["month"]), (INCOME, row["period"])) if not got and (name, market) in failed]
    lost += [] if rows else failed.values()
    trouble = {"problem": lost[0]} if lost else {}
    if not rows:
        return event, result("failed" if lost else "not_found", **trouble)
    return event.model_copy(update={"documents": [*event.documents, *docs]}), result("added", companies=rows, **trouble)


def quarter_alone(audit):
    """What the tables leave open about the first company, as a question for the second search.

    They give the year to date, and an average over several quarters hides a turn in the last one. So the
    latest quarter is looked up on its own, with the one before it and the same quarter a year ago.
    """
    row = next(iter((audit or {}).get("companies", ())), None)
    if not row or not row["period"]:
        return None
    year, period = row["period"].split(" 年")
    year, number = int(year), next(int(n) for n, (name, _) in PERIODS.items() if name == period)
    latest, last, before = (f"{y} 年第{'一二三四'[n - 1]}季" for y, n in ((year, number), (year, number - 1) if number > 1 else (year - 1, 4), (year - 1, number)))
    figures = "營業收入、毛利率、營業利益與歸屬母公司淨利"
    if number == 1:
        question, wanted = f"{last}與 {before}單季的{figures}各是多少？{latest}的數字已經有了。", (last, before)
    else:
        question = (f"{latest}單季（不是累計）的{figures}各是多少，和 {last}、{before}的單季相比如何？{year} 年{period}的累計數已經有了；"
                    f"查不到單季時，改找 {year} 年{PERIODS[str(number - 1)][0]}的累計數，兩者相減就是單季。")
        wanted = (latest, last, before)
    return {"question": f"{row['name']}（{row['code']}）{question}", "metric": f"單季的{figures}", "period": "、".join(wanted),
            "source": "合併財務報告的綜合損益表（列有單季與去年同期）、法人說明會簡報、季度業績新聞稿",
            "changes": "累計數會蓋住最近一季的轉折。單季利潤率和累計數差很多時，主假說、影響大小與劇本都要改以單季為準。"}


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

    parser = argparse.ArgumentParser(description="Print revenue, margins, earnings and share count from Taiwan's open data.")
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
