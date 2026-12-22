"""Estimates that rest on an assumption, kept apart from what the issuer disclosed.

The model names the inputs and writes a formula; the arithmetic is done here. An input counts as
disclosed only when the passage quoted for it is in the cited evidence and prints that number. One
that fails is shown with the assumptions, whatever the model called it.
"""
from __future__ import annotations

import ast
from itertools import product
from math import isfinite
import re

from . import native_check
from .schema import Nonempty, Schema

TAG = "劇本推估"
# Models write both [S1] and a bare S1.
CITED = re.compile(r"(?:(?=\[)|(?<![A-Za-z0-9&-]))\[?(S\d{1,2})(?![A-Za-z0-9])\]?")
_SCALES = {"十億": 1e9, **native_check._SCALES}
_SCALE = re.compile("十億|" + native_check._SCALE, re.I)
_PRINTED = re.compile(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s?-?(" + _SCALE.pattern + ")?", re.I)
# 「15 至 20 億」 and "$1.5 to $1.7 billion" print the scale once.
_UPPER = re.compile(r"\s*(?:至|到|~|-|to|and)\s*[^\d\s]{0,4}\s?\d+(?:\.\d+)?\s?-?(" + _SCALE.pattern + ")", re.I)
_TABLE = re.compile(r"in (thousand|million|billion)s", re.I)
# Unit conversions and calendar lengths. Any other number in a formula is an input nobody listed.
_PLAIN = {float(10 ** n) for n in range(13)} | {0.01, 0.1, 2.0, 3.0, 4.0, 7.0, 12.0, 24.0, 52.0, 360.0, 365.0, 366.0}
_LIMIT = 10


# Only a name and a formula are indispensable. An empty field elsewhere is pointed out; it must not cost the whole brief.
class Disclosed(Schema):
    key: str
    name: Nonempty
    value: float
    unit: str
    evidence_id: str
    quote: str


class Assumed(Schema):
    key: str
    name: Nonempty
    low: float
    mid: float
    high: float
    unit: str
    reason: str
    replace_with: str


class Estimate(Schema):
    name: Nonempty
    unit: str
    disclosed: list[Disclosed]
    assumed: list[Assumed]
    formula: Nonempty
    meaning: str


class _Problem(ValueError):
    pass


def _plain_text(value):
    return re.sub(r"\W+", " ", native_check._text(value)).strip().lower()


def _doubt(row, quotes):
    """Why this input cannot be called disclosed, or ``None``."""
    source = quotes.get(row["evidence_id"].strip("[] "))
    if source is None:
        return f"沒有 {row['evidence_id']} 這份證據"
    if not re.search(rf"(?<!\d){re.escape(_plain_text(row['quote']))}(?!\d)", _plain_text(source)):
        return f"{row['evidence_id']} 裡沒有這段文字"
    scale, heading, value = _SCALE.search(row["unit"].split("/")[0]), _TABLE.search(source), abs(row["value"])
    places = len(f"{value:.10f}".rstrip("0").partition(".")[2])
    factor, text = _SCALES[scale.group().lower()] if scale else 1, native_check._text(row["quote"])
    for m in _PRINTED.finditer(text):
        upper = _UPPER.match(text, m.end(1))
        word = m[2] or (upper[1] if upper else heading[1] if heading and scale else None)
        printed = float(m[1]) * (_SCALES[word.lower()] if word else 1)
        # Rounded as shown, and by no more than 1%.
        if abs(printed - value * factor) <= min(10 ** -places * factor / 2, printed / 100) * 1.000001:
            return None
    return "引文裡沒有這個數字"


def _parse(formula):
    text = native_check._text(formula).replace("×", "*").replace("÷", "/")
    side = max(text.split("="), key=lambda part: len(re.findall(r"[-+*/]", part)))  # "S1 = (A-B)*C" and "(A-B)*C = 308"
    if len(side) > 500:
        raise _Problem("算式過長")
    try:
        return ast.parse(side.strip(), mode="eval").body
    except (SyntaxError, ValueError) as exc:
        raise _Problem("算式無法解析") from exc


def _names(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} - {"min", "max"}


def _value(node, values):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id in values:
        return values[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return _value(node.operand, values) * (-1 if isinstance(node.op, ast.USub) else 1)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("min", "max") and node.args and not node.keywords:
        return {"min": min, "max": max}[node.func.id](_value(a, values) for a in node.args)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
        a, b = _value(node.left, values), _value(node.right, values)
        if isinstance(node.op, ast.Div):
            if not b:
                raise _Problem("算式除以零")
            return a / b
        return a + b if isinstance(node.op, ast.Add) else a - b if isinstance(node.op, ast.Sub) else a * b
    raise _Problem("算式只能用代號、四則運算、min 與 max")


def _compute(tree, fixed, assumed, problems):
    """The result, its range, and the one assumption that moves it most."""
    middle = {**fixed, **{r["key"]: r["mid"] for r in assumed}}
    ends = {r["key"]: (r["low"], r["high"]) for r in assumed if r["low"] != r["high"]}
    if len(ends) > _LIMIT:
        raise _Problem(f"假設超過 {_LIMIT} 個，無法列出範圍")
    cases = [middle, *(middle | dict(zip(ends, corner)) for corner in product(*ends.values()))]
    reached = [_value(tree, case) for case in cases]
    if not all(map(isfinite, reached)):
        raise _Problem("結果大到無法計算")
    divisors = [n.right for n in ast.walk(tree) if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div)]
    if any(len({_value(d, case) > 0 for case in cases}) > 1 for d in divisors):
        problems.append("除數在假設範圍內會經過零，範圍不可靠")
    problems += [f"{r['key']} 的中間值不在低與高之間" for r in assumed if not min(r["low"], r["high"]) <= r["mid"] <= max(r["low"], r["high"])]
    alone = {key: sorted(_value(tree, middle | {key: end}) for end in pair) for key, pair in ends.items()}
    top = max(alone, key=lambda key: alone[key][1] - alone[key][0], default=None)
    return ({"low": min(reached), "mid": reached[0], "high": max(reached)},
            {"key": top, "low": alone[top][0], "high": alone[top][1]} if top else None)


def _one(number, row, quotes):
    problems, result, top = [], None, None
    disclosed, unverified = [], []
    for item in row["disclosed"]:
        doubt = _doubt(item, quotes)
        (unverified if doubt else disclosed).append({**item, "problem": doubt} if doubt else item)
    keys = [r["key"] for r in (*row["disclosed"], *row["assumed"])]
    try:
        if len(set(keys)) != len(keys):
            raise _Problem("同一個代號用了兩次")
        tree = _parse(row["formula"])
        used = _names(tree)
        if used - set(keys):
            raise _Problem("算式用了沒有列出的代號 " + "、".join(sorted(used - set(keys))))
        hidden = sorted({n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and type(n.value) in (int, float)} - _PLAIN)
        if hidden:
            problems.append("算式裡有沒列成輸入的數字 " + "、".join(show(n) for n in hidden))
        if set(keys) - used:
            problems.append("列了但沒用到的輸入 " + "、".join(sorted(set(keys) - used)))
        result, top = _compute(tree, {r["key"]: r["value"] for r in row["disclosed"]}, row["assumed"], problems)
    except (_Problem, OverflowError, RecursionError) as exc:
        problems.append(str(exc) if isinstance(exc, _Problem) else "算式無法計算")
    problems += [f"{r['key']} 沒有寫為何這樣假設" for r in row["assumed"] if not r["reason"]]
    if not row["assumed"] and not unverified:
        problems.append("沒有任何假設，這是計算，不是推估")
    return {"id": f"S{number}", "name": row["name"], "unit": row["unit"], "result": result, "formula": row["formula"],
            "disclosed": disclosed, "assumed": row["assumed"], "unverified": unverified, "most_sensitive": top,
            "meaning": row["meaning"], "problems": problems}


def compute(rows, packet):
    """Work out every estimate, in order: the first is ``S1``."""
    quotes = {str(r["id"]): r.get("quote") for r in packet.get("evidence", ())}
    return [_one(n, row, quotes) for n, row in enumerate(rows, 1)]


def show(value, digits=10):
    """Plain digits with thousands separators; never an exponent."""
    text = f"{float(f'{value:.{digits}g}'):,.10f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _unit(text, unit):
    return text + (unit if unit == "%" else f" {unit}" if unit else "")


def _span(low, mid, high, unit, digits=10):
    low, mid, high = (show(v, digits) for v in (low, mid, high))
    return _unit(mid, unit) + (f"（{low} 至 {high}）" if low != high else "")


def outcome(row):
    """The result as readers see it, for example ``308 萬美元（220 至 354）``."""
    result = row["result"]
    return _span(result["low"], result["mid"], result["high"], row["unit"], 3) if result else "無法計算"


def _figures(*pairs):
    return [(v, kind) for number, unit in pairs for _, v, kind, _ in native_check.figures(f"{abs(number):.10f}{unit}")]


def _gives(row, shown):
    """The estimate has this figure as a result or an input. Prose rounds, so 5% is allowed."""
    result, inputs = row["result"] or {}, [*row["disclosed"], *row["unverified"]]
    known = _figures(*((v, row["unit"]) for v in result.values()), *((r["value"], r["unit"]) for r in inputs),
                     *((r[k], r["unit"]) for r in row["assumed"] for k in ("low", "mid", "high")))
    return any(kind == k and abs(value - v) <= max(step * 0.500001, 0.05 * v)
               for _, value, kind, step in native_check.figures(shown) for v, k in known)


def _is_result(row, shown):
    """The figure is the estimate's middle result at the precision shown, and near it."""
    known = _figures((row["result"]["mid"], row["unit"])) if row["result"] else []
    return any(kind == k and abs(value - v) <= min(step * 0.500001, 0.05 * v)
               for _, value, kind, step in native_check.figures(shown) for v, k in known)


def trace(text, shown, rows):
    """How a figure in the prose relates to the estimates: ``(status, ids)``.

    ``matched`` when a clause showing it cites an estimate that gives it, or works it out from one in
    sight (「600÷109＝5.5 倍」), ``differs`` when an estimate is cited right after it and gives something
    else, ``unmarked`` when it equals a result and no clause says so, else ``None``.
    """
    by_id, claimed, figure = {r["id"]: r for r in rows}, [], r"(?<![\d.])" + re.escape(shown)
    for clause in re.split(r"[\n。;!?]", native_check._text(text)):
        clause = re.sub(r"\s+", " ", clause)
        if re.search(figure, clause):
            cited = [i for i in dict.fromkeys(CITED.findall(clause)) if i in by_id]
            hits = cited if re.search(r"=\s?約?\s?" + figure, clause) else [i for i in cited if _gives(by_id[i], shown)]
            if hits:
                return "matched", hits
            claimed += [i for i in re.findall(figure + r"\D{0,8}?(S\d{1,2})(?!\d)", clause) if i in by_id]
    if claimed:
        return "differs", list(dict.fromkeys(claimed))
    same = [r["id"] for r in rows if _is_result(r, shown)]
    return ("unmarked", same) if same else (None, [])


def mark(text, rows):
    """Show ``[S1]`` as an estimate, so it cannot be read as an evidence number."""
    ids = {r["id"] for r in rows}
    return CITED.sub(lambda m: f"【{TAG} {m[1]}】" if m[1] in ids else m[0], text)


def _formula(text):
    for sign, shown in (("*", "×"), ("/", "÷"), ("-", "−"), ("+", "+")):
        text = re.sub(rf"\s*[{re.escape(sign)}{shown}]\s*", f" {shown} ", text)
    return re.sub(r"(^|\() − ", r"\1−", text)


def _input(row, amount, note):
    return f"- {row['key']}　{row['name']}　{amount}。{note}"


def markdown(rows):
    """One block per estimate. Inputs with a source and assumptions are listed apart."""
    out = []
    for row in rows:
        out += [f"### 【{TAG} {row['id']}】{row['name']}", "", f"**{outcome(row)}**", "", f"算式　{_formula(row['formula'])}", ""]
        if row["disclosed"]:
            out += ["有揭露依據的輸入", ""]
            out += [_input(r, _span(*[r["value"]] * 3, r["unit"]), f"[{r['evidence_id'].strip('[] ')}]「{r['quote']}」") for r in row["disclosed"]] + [""]
        if row["assumed"] or row["unverified"]:
            out += ["假設的輸入", ""]
            for r in row["assumed"]:
                low, high = sorted((r["low"], r["high"]))
                out.append(_input(r, _span(low, r["mid"], high, r["unit"]), f"理由：{mark(r['reason'], rows)}" + f"　要查：{mark(r['replace_with'], rows)}" * bool(r["replace_with"])))
            out += [_input(r, _span(*[r["value"]] * 3, r["unit"]), f"模型寫成已揭露，但{r['problem']}，所以列在這裡。") for r in row["unverified"]] + [""]
        top = row["most_sensitive"]
        if top:
            name = next(r["name"] for r in row["assumed"] if r["key"] == top["key"])
            out += [f"影響最大的假設　{top['key']} {name}。只動它，結果為 {show(top['low'], 3)} 至 {_unit(show(top['high'], 3), row['unit'])}。", ""]
        out += [f"怎麼解讀　{mark(row['meaning'], rows)}", ""]
        out += [f"- 程式提醒　{p}。" for p in row["problems"]] + [""] * bool(row["problems"])
    return out
