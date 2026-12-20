"""Single-issuer CSV intake. No network, archive, credentials or ledger access."""

import csv
import io
import re
from datetime import date
from decimal import Decimal
from hashlib import sha256

from pydantic import ConfigDict, Field, ValidationError

from .. import analyst_numbers as v1
from .. import analyst_v3 as v3
from .. import tw_earnings as tw
from ..schema import Schema
from .examples import example

IDENTITY = ("origin", "code", "issuer", "sector", "target", "as_of", "unit")
FLOWS = (
    "revenue",
    "gross",
    "operating",
    "net_group",
    "noncontrolling",
    "net_owner",
    "preferred",
)
HEADER = (
    *IDENTITY,
    "kind",
    "period",
    "published",
    "obtained",
    "source",
    "locator",
    *FLOWS,
    "basic_eps_q",
    "weighted_shares_m_q",
    "news",
)
SCALE = {"TWD_k": Decimal("0.001"), "TWD_m": Decimal(1)}


class Upload(Schema):
    model_config = ConfigDict(str_strip_whitespace=False)
    csv_text: str = Field(min_length=1, max_length=65536)


def number(raw, key):
    value = raw[key]
    if not re.fullmatch(r"-?[0-9]{1,14}(?:\.[0-9]{1,9})?", value):
        raise ValueError(f"{key} 請輸入十進位數字，不含千分位。")
    return Decimal(value)


def parse(text):
    if len(text.encode("utf-8")) > 65536 or "\x00" in text:
        raise ValueError("請提供 64 KiB 內的 UTF-8 CSV。")
    try:
        reader = csv.reader(
            io.StringIO(text.removeprefix("\ufeff"), newline=""), strict=True
        )
        if tuple(next(reader, [])) != HEADER:
            raise ValueError("請依 CSV 範本保留欄名與順序。")
        rows = []
        for fields in reader:
            if (
                len(fields) != len(HEADER)
                or any(len(x) > 2048 for x in fields)
                or len(rows) >= 143
            ):
                raise ValueError(f"第 {reader.line_num} 行欄位或長度錯誤。")
            rows.append(dict(zip(HEADER, (f.strip() for f in fields), strict=True)))
    except csv.Error as e:
        raise ValueError("CSV 引號或欄位有誤。") from e
    if not rows or rows[0]["kind"] != "event":
        raise ValueError("首筆須為季初事件 event。")
    return rows


def convert(text):
    rows = parse(text)
    head = rows[0]
    target = head["target"]
    if (
        head["origin"] not in ("example", "research")
        or head["unit"] not in SCALE
        or not re.fullmatch("20[0-9]{2}Q[1-4]", target)
    ):
        raise ValueError("請核對 origin、unit 與 target。")
    scale = SCALE[head["unit"]]
    cutoff = date.fromisoformat(head["as_of"])
    start = int(target[:4]) * 12 + 3 * (int(target[-1]) - 1)
    first = tw.ym(start)
    flows = {}
    hist = {}
    years = {}
    known = []
    statements = []
    trail = []
    checked = []
    seen = set()
    for line, row in enumerate(rows, 2):
        kind, period = row["kind"], row["period"]
        try:
            if any(row[k] != head[k] for k in IDENTITY):
                raise ValueError("公司、來源類型、單位、截止日與預測季須一致。")
            if period in seen:
                raise ValueError("期間重複。")
            seen.add(period)
            pub = date.fromisoformat(row["published"])
            got = date.fromisoformat(row["obtained"])
            if not pub <= got <= cutoff:
                raise ValueError("須滿足公告日 ≤ 取得日 ≤ 截止日。")
            tw.check_link(row["source"])
            if not 1 <= len(row["locator"]) <= 210:
                raise ValueError("請標示來源位置。")
            trail.append(
                {
                    "item": kind + "/" + period,
                    "as_of": pub.isoformat(),
                    "obtained": got.isoformat(),
                    "url": row["source"],
                    "locator": row["locator"],
                }
            )
            sales = number(row, "revenue") * scale
            if kind in ("event", "month"):
                if any(
                    row[k] for k in (*FLOWS[1:], "basic_eps_q", "weighted_shares_m_q")
                ):
                    raise ValueError("事件與月報只能輸入營收。")
                if kind == "event":
                    if line != 2 or period != target:
                        raise ValueError("請核對季初事件的預測季。")
                    event = tw.Event(
                        code=row["code"],
                        issuer=row["issuer"],
                        source=row["source"],
                        published=pub,
                        news=row["news"],
                        locator=row["locator"],
                        reported_previous_m=float(sales),
                    )
                    continue
                if (
                    row["news"]
                    or not re.fullmatch(r"20[0-9]{2}-(0[1-9]|1[0-2])", period)
                    or pub <= v1.month_end(period)
                ):
                    raise ValueError("月報須於該月結束後公告。")
                if period < first:
                    hist[period] = float(sales)
                    years[period[:4]] = row["source"]
                else:
                    known.append(
                        tw.Observation(
                            month=period,
                            source=row["source"],
                            available=got,
                            sales_m=float(sales),
                        )
                    )
                continue
            if (
                kind not in ("quarter", "ytd")
                or not re.fullmatch(r"20[0-9]{2}Q[1-4]", period)
                or period >= target
                or row["news"]
            ):
                raise ValueError("只接受預測季之前的單季 quarter 或年初累計 ytd。")
            amounts = {k: number(row, k) * scale for k in FLOWS}
            if amounts["net_group"] - amounts["noncontrolling"] != amounts["net_owner"]:
                raise ValueError("合併淨利扣除非控制權益後須等於歸母淨利。")
            if amounts["preferred"]:
                raise ValueError("特別股股利須另核對普通股分子，暫停匯入。")
            if kind == "ytd":
                flows[period] = amounts
                if period[-1] != "1":
                    previous = period[:-1] + str(int(period[-1]) - 1)
                    if previous not in flows:
                        raise ValueError("前一季須有同年度累計數，禁止與單季欄相減。")
                    amounts = {k: x - flows[previous][k] for k, x in amounts.items()}
            eps = number(row, "basic_eps_q")
            shares = (
                number(row, "weighted_shares_m_q")
                if row["weighted_shares_m_q"]
                else None
            )
            if shares is not None and (
                shares <= 0
                or abs(amounts["net_owner"] - eps * shares) > Decimal("0.011") * shares
            ):
                raise ValueError("歸母淨利、單季基本 EPS 與加權平均股數不符。")
            stmt = v1.Statement(
                period=period,
                published=pub,
                source=row["source"],
                revenue_m=float(amounts["revenue"]),
                gross_m=float(amounts["gross"]),
                operating_m=float(amounts["operating"]),
                net_m=float(amounts["net_owner"]),
                eps=float(eps),
                shares_m=float(shares) if shares is not None else None,
            )
            statements.append(stmt)
            checked.append(
                {
                    "period": period,
                    "kind": kind,
                    "revenue_m": stmt.revenue_m,
                    "net_m": stmt.net_m,
                    "eps": stmt.eps,
                    "shares_m": stmt.shares_m,
                }
            )
        except (ValueError, OverflowError) as e:
            msg = e.errors()[0]["msg"] if isinstance(e, ValidationError) else str(e)
            if "isoformat" in msg:
                msg = "請使用 YYYY-MM-DD 日期。"
            raise ValueError(f"第 {line} 筆（含標題） {msg[:125]}") from e
    for item in checked:
        k = item["period"]
        t = int(k[:4]) * 12 + 3 * (int(k[-1]) - 1)
        months = [tw.ym(t + j) for j in range(3)]
        if any(m not in hist for m in months):
            raise ValueError(k + " 缺少對應月報。")
        total = sum(hist[m] for m in months)
        item["gap_m"] = item["revenue_m"] - total
        item["monthly_total_m"] = total
        item["limit_m"] = max(5, 0.001 * total)
        if abs(item["gap_m"]) > item["limit_m"]:
            raise ValueError(f"{k} 月季營收超出容差，月報合計 {total:,.3f}、季報 {item['revenue_m']:,.3f}、差額 {item['gap_m']:+,.3f}、容差 {item['limit_m']:,.3f} 百萬元。保留原數，請核對期間與單位。")
    try:
        request = tw.Request(
            brief=tw.Brief(target=target, event=event, history=hist),
            observations=sorted(known, key=lambda o: o.month),
        )
        packet = v1.Packet(
            code=head["code"],
            as_of=cutoff,
            unit="TWD_m",
            eps_basis="basic",
            sales=request,
            history_sources=years,
            quarters=statements,
            locator="CSV 明細，歸母淨利與單季基本 EPS",
        )
        data = v3.Input(packet=packet, sector=head["sector"])
    except ValidationError as e:
        raise ValueError(e.errors()[0]["msg"][:140]) from e
    proof = {
        "sha256": sha256(text.encode()).hexdigest(),
        "months": len(hist),
        "observed": len(known),
        "quarters": checked,
        "method": v1.share_base(statements[-4:])[1],
    }
    return head["origin"], data, trail, proof


def template():
    obj = example()["data"]
    p = obj["packet"]
    sales = p["sales"]
    event = sales["brief"]["event"]
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=HEADER)
    writer.writeheader()

    def emit(kind, period, published, source, revenue, **extra):
        writer.writerow(
            dict(
                origin="example",
                code=p["code"],
                issuer=event["issuer"],
                sector=obj["sector"],
                target=sales["brief"]["target"],
                as_of=p["as_of"],
                unit="TWD_m",
                kind=kind,
                period=period,
                published=published,
                obtained=published,
                source=source,
                locator="合成示範",
                revenue=revenue,
                **extra,
            )
        )

    emit(
        "event",
        sales["brief"]["target"],
        event["published"],
        event["source"],
        event["reported_previous_m"],
        news=event["news"],
    )
    for m, x in sales["brief"]["history"].items():
        emit(
            "month",
            m,
            tw.ym(int(m[:4]) * 12 + int(m[-2:])) + "-10",
            p["history_sources"][m[:4]],
            x,
        )
    for x in sales["observations"]:
        emit("month", x["month"], x["available"], x["source"], x["sales_m"])
    for q in p["quarters"]:
        emit(
            "quarter",
            q["period"],
            q["published"],
            q["source"],
            q["revenue_m"],
            gross=q["gross_m"],
            operating=q["operating_m"],
            net_group=q["net_m"] + 1,
            noncontrolling=1,
            net_owner=q["net_m"],
            preferred=0,
            basic_eps_q=q["eps"],
            weighted_shares_m_q=q["shares_m"],
        )
    return out.getvalue()
