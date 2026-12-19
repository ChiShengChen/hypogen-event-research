"""Read-only scenario arithmetic for contracts bound to a stored event.

The server owns the formula, rate and clock. Users supply matched records,
never a formula or a prediction. No rows enter an observation or model prompt.
"""

import calendar
import re
from decimal import Decimal, localcontext
from fractions import Fraction
from typing import Annotated, NamedTuple

from pydantic import Field, StrictBool

from . import settlement
from .earnings import EarningsError
from .schema import Schema

Cell = Annotated[str, Field(min_length=1, max_length=180000)]
Row = Annotated[dict[str, Cell], Field(min_length=2, max_length=8)]
Rows = Annotated[list[Row], Field(min_length=1, max_length=500)]


class Worksheet(Schema):
    formula_id: str = Field(pattern=r"^[a-f0-9]{64}$")
    current: Rows
    baseline: Rows
    complete: StrictBool


def _number(text):
    if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,6})?", text):
        raise EarningsError("金額與用量請填非負數字，最多十二位整數和六位小數。")
    return Fraction(text)


def _days(text):
    if not re.fullmatch(r"[0-9]{1,5}", text):
        raise EarningsError("請用非負整數填入帳齡天數。")
    return int(text)


def _series(text, size=None):
    values = text.split()
    if not values or len(values) > 44640 or (size is not None and len(values) != size):
        raise EarningsError("請按相同時段逐一對齊，填足整月筆數，零值也要列入。")
    return [_number(x) for x in values]


def _fmt(value):
    # Signs and differences are calculated before rounding. Keep very small nonzeros visible.
    with localcontext() as ctx:
        ctx.prec = 14
        return format(Decimal(value.numerator) / Decimal(value.denominator), "f")


class Measure(NamedTuple):
    value: Fraction
    parts: dict
    proxy: Fraction


# Diagnostics are fixed before seeing the data. A proxy may have a different unit.
# Compare signs only, never subtract the two deltas or treat agreement as validation.
_PROXY = {
    "peak": ("各月最高平均功率的平均值", "kW"),
    "energy": ("每合格單位耗電量，忽略時段價差", "度／合格單位"),
    "monthly": ("全期一次互抵的淨短缺占比", "百分點"),
    "interval": ("逐段正缺口占比，含整月淨短缺", "百分點"),
    "brand": ("按成交額抽成，未扣退款的每櫃組間差", "元／櫃"),
    "store": ("未扣出清補款的每櫃組間差", "元／櫃"),
    "individual": ("用簽認日起算的逾期餘額占已簽款比例", "百分點"),
    "joint": ("受末棟限制的金額，未按簽認規模調整", "元"),
}


def _direction(delta):
    return "upper" if delta > 0 else "lower" if delta < 0 else "tie"


def _comparison(rule, current, baseline, delta):
    return comparison(*_PROXY[rule], current, baseline, delta)


def comparison(label, unit, current, baseline, delta):
    change = current - baseline
    if delta * change < 0:
        effect = "opposite"
    elif change == 0 and delta:
        effect = "missed"
    elif delta == 0 and change:
        effect = "vanished"
    else:
        effect = "same_sign"
    return {
        "label": label,
        "unit": unit,
        "current": _fmt(current),
        "baseline": _fmt(baseline),
        "delta": _fmt(change),
        "direction": _direction(change),
        "effect": effect,
    }


def _ratio(amount, count, trace, percentage=True):
    if count <= 0:
        raise EarningsError("分母為零，無法計算。請確認資料涵蓋完整母體。")
    factor = 100 if percentage else 1
    return factor * Fraction(amount, count), {"分子": amount, "分母": count, **trace}


def _month(label):
    if not re.fullmatch(r"[1-9][0-9]{3}-(?:0[1-9]|1[0-2])", label):
        raise EarningsError("計費月代號請用 YYYY-MM。")
    return tuple(map(int, label.split("-")))


def _periods(rule, period, a, b):
    months = {_month(r["id"]) for r in a}
    before = {_month(r["id"]) for r in b}
    if len(months) != len(before) or max(before) >= min(months):
        raise EarningsError("基準須早於觀察期，兩期需有等量且不重疊的計費月。")
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}", period) and months != {_month(period)}:
        raise EarningsError("計費月須與觀察月一致。")
    if re.fullmatch(r"[0-9]{4}年?", period) and months != {
        (int(period[:4]), m) for m in range(1, 13)
    }:
        raise EarningsError("請提供觀察年度的全部計費月。")
    q = re.fullmatch(r"(\d{4})\s*(?:[Qq]|年第?)([1-4一二三四])季?", period)
    if q:
        digit = q[2]
        quarter = int(digit) if digit.isascii() else "一二三四".index(digit) + 1
        if months != {(int(q[1]), quarter * 3 - i) for i in range(3)}:
            raise EarningsError("請提供原觀察季度的全部計費月。")
    if rule in ("interval", "monthly"):
        if {(y - 1, m) for y, m in months} != before:
            raise EarningsError("供需應對照上年同期，並逐月分開結算。")
    elif rule == "peak":
        if len({_number(r["rate"]) for r in a + b}) != 1 or not _number(a[0]["rate"]):
            raise EarningsError("兩期需採同一正的需量單價。")
    elif len({tuple(_series(r["rates"])) for r in a + b}) != 1:
        raise EarningsError("請按相同順序使用共同時段費率。")


def _electricity(rule, terms, rows):
    numerator = denominator = gross = net = raw = 0
    for r in rows:
        if rule in ("peak", "energy"):
            denominator += _number(r["good"])
            if rule == "peak":
                raw += _number(r["peak"])
                numerator += _number(r["peak"]) * _number(r["rate"])
            else:
                prices = _series(r["rates"])
                loads = _series(r["usage"], len(prices))
                raw += sum(loads)
                numerator += sum(x * p for x, p in zip(loads, prices, strict=True))
        elif rule == "monthly":
            demand = _number(r["load"])
            denominator += demand
            raw += demand - _number(r["supply"])
            net += max(demand - _number(r["supply"]), 0)
        else:
            minutes = terms["minutes"]
            if 1440 % minutes:
                raise EarningsError("只支援可整除一日的固定結算時段。")
            count = calendar.monthrange(*_month(r["id"]))[1] * (1440 // minutes)
            loads, supply = (_series(r[k], count) for k in ("load", "supply"))
            denominator += sum(loads)
            gross += sum(max(x - y, 0) for x, y in zip(loads, supply, strict=True))
            net += max(sum(loads) - sum(supply), 0)
    if rule in ("peak", "energy"):
        value, parts = _ratio(numerator, denominator, {"計費月數": len(rows)}, False)
        return Measure(
            value, parts, raw / (len(rows) if rule == "peak" else denominator)
        )
    trace = {"月淨短缺合計（度）": net}
    if rule == "interval":
        trace["逐段正缺口合計（度）"] = gross
    value, parts = _ratio(
        gross - net if rule == "interval" else net, denominator, trace
    )
    proxy = gross if rule == "interval" else max(raw, 0)
    return Measure(value, parts, 100 * proxy / denominator)


def _retail(rule, terms, rows):
    groups = {"trial": [], "control": []}
    raw = {"trial": 0, "control": 0}
    rate = _number(terms["percent"]) / 100
    for r in rows:
        if r["group"] not in groups:
            raise EarningsError("每櫃須指定 trial 或 control。")
        if r["closed"] != "yes" or (rule == "store" and r["settled"] != "yes"):
            raise EarningsError(
                "尚未完成退貨退款或必要的出清補款結算，請勿排除未完成的櫃位。"
            )
        sales, refund = _number(r["sales"]), _number(r["refund"])
        paid = _number(r["paid"]) if rule == "store" else 0
        if paid > refund or refund > sales:
            raise EarningsError("同批出清折價補款不可超過退款，退款不可超過成交額。")
        raw[r["group"]] += rate * (sales - refund if rule == "store" else sales)
        groups[r["group"]].append(rate * (sales - refund) - paid)
    t, c = groups.values()
    if not t or not c:
        raise EarningsError("試行及照舊兩組都要有可比櫃位。")
    return Measure(
        sum(t) / len(t) - sum(c) / len(c),
        {
            "試行組貢獻": sum(t),
            "試行櫃數": len(t),
            "照舊組貢獻": sum(c),
            "照舊櫃數": len(c),
        },
        raw["trial"] / len(t) - raw["control"] / len(c),
    )


def _claims(rule, terms, rows):
    numerator = denominator = pending = raw = 0
    for r in rows:
        amount = _number(r["amount"])
        if not amount:
            raise EarningsError("已簽認的每筆尾款金額須為正數。")
        if rule == "joint":
            if r["released"] not in ("yes", "no"):
                raise EarningsError("請確認末棟是否已簽認。")
            denominator += amount
            if r["released"] == "no":
                numerator += amount
            continue
        balance = _number(r["balance"])
        if balance > amount:
            raise EarningsError("未收餘額不得超過原請款額。")
        if _days(r["age"]) > terms["days"]:
            raw += balance
        if r["receipt"] == "未收件":
            if balance != amount:
                raise EarningsError("未收件已有回款，請先釐清預收或沖抵項目。")
            pending += amount
            continue
        days = _days(r["receipt"])
        if days > _days(r["age"]):
            raise EarningsError("收件不可早於簽認。")
        denominator += amount
        if days > terms["days"]:
            numerator += balance
    trace = (
        {
            "尚未收件金額": pending,
            "已簽認總額": pending + denominator,
            "尚未收件占比（%）": 100 * pending / (pending + denominator),
        }
        if rule == "individual"
        else {}
    )
    value, parts = _ratio(numerator, denominator, trace)
    return Measure(
        value,
        parts,
        numerator if rule == "joint" else 100 * raw / (pending + denominator),
    )


def compute(report, sheet: Worksheet):
    pool = settlement.generate(report)
    if not pool["ready"] or pool["formula_id"] != sheet.formula_id:
        raise EarningsError("請依本版原文重新取得結算算式。")
    if not sheet.complete:
        raise EarningsError("請確認兩期範圍完整且可比，零值也已列入。")
    spec = pool["settlement"]
    a, b = sheet.current, sheet.baseline
    columns = {"id", *spec["fields"]}
    if sum(len(v) for r in a + b for v in r.values()) > 2000000:
        raise EarningsError("試算資料過長，請限縮範圍。")
    for rows in (a, b):
        if any(set(r) != columns or len(r.get("id", "")) > 64 for r in rows):
            raise EarningsError("請按本版算式填妥每列，不能增減欄位。")
        if len({r["id"] for r in rows}) != len(rows):
            raise EarningsError("同一期的列代號不可重複。")
    rule = spec["rule"]
    if rule in ("brand", "store"):
        if {r["id"]: r["group"] for r in a} != {r["id"]: r["group"] for r in b}:
            raise EarningsError("兩期櫃位代號與試行分組須相同。")
        aggregate = _retail
    elif rule in ("individual", "joint"):
        if rule == "individual" and len({_days(r["age"]) for r in a + b}) != 1:
            raise EarningsError("兩期請先限定在同一簽認帳齡，再比較收件和回款。")
        aggregate = _claims
    else:
        _periods(rule, report["horizon"], a, b)
        aggregate = _electricity
    now, base = (aggregate(rule, spec["terms"], rows) for rows in (a, b))
    delta = now.value - base.value

    def show(pair):
        return {
            "value": _fmt(pair.value),
            "parts": {k: _fmt(v) for k, v in pair.parts.items()},
        }

    return {
        "formula_id": sheet.formula_id,
        "current": show(now),
        "baseline": show(base),
        "delta": _fmt(delta),
        "unit": pool["candidates"][0]["plan"]["unit"],
        "direction": _direction(delta),
        "comparison": _comparison(rule, now.proxy, base.proxy, delta),
        "notice": "依填入明細試算，最多顯示十四位有效數字。資料完整性與經濟解釋仍須核對。未登記、未寫入查證。",
    }
