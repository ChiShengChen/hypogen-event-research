"""Estimates that rest on an assumption, kept apart from what the issuer disclosed.

The model names the inputs and writes a formula; the arithmetic is done here. An input counts as
disclosed only when the passage quoted for it is in the cited evidence and prints that number. One
that fails is shown with the assumptions, whatever the model called it.

A middle value built on a guess says little. Each estimate therefore names the result at which the
conclusion would change, and the program works backwards: how far each assumption has to move, alone,
to get there.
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
_SCALES = native_check._SCALES
_SCALE = re.compile(native_check._SCALE, re.I)
_PRINTED = re.compile(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)" + native_check._CLOSED + r"\s?-?(" + _SCALE.pattern + ")?", re.I)
# 「15 至 20 億」, 「10,306 對 6,367 千美元」 and "$1.5 to $1.7 billion" print the scale once.
_UPPER = re.compile(r"\s*(?:至|到|對|與|和|、|~|-|to|and|vs\.?)\s*[^\d\s]{0,4}\s?\d+(?:\.\d+)?\s?-?(" + _SCALE.pattern + ")", re.I)
ANNOUNCEMENT = "公告"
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
    threshold: float
    threshold_basis: str
    if_above: str
    if_below: str


class _Problem(ValueError):
    pass


def _plain_text(value):
    return re.sub(r"\W+", " ", native_check._text(value)).strip().lower()


def _doubt(row, quotes):
    """Why this input cannot be called disclosed, or ``None``."""
    source = quotes.get(row["evidence_id"].strip("[] "))
    if source is None:
        return f"沒有 {row['evidence_id']} 這份證據" if row["evidence_id"] else "沒有寫明是哪份證據"
    if not re.search(rf"(?<!\d){re.escape(_plain_text(row['quote']))}(?!\d)", _plain_text(source)):
        return f"{row['evidence_id']} 裡沒有這段文字"
    scale, value = _SCALE.search(row["unit"].split("/")[0]), abs(row["value"])
    heading = native_check.table_scale(source) if scale else None
    places = len(f"{value:.10f}".rstrip("0").partition(".")[2])
    factor, text, seen = _SCALES[scale.group().lower()] if scale else 1, native_check._text(row["quote"]), False
    for m in _PRINTED.finditer(text):
        seen |= float(m[1]) == value
        upper = _UPPER.match(text, m.end(1))
        word = m[2] or (upper and upper[1])
        printed = float(m[1]) * (_SCALES[word.lower()] if word else heading or 1)
        # Rounded as shown, and by no more than 1%.
        if abs(printed - value * factor) <= min(10 ** -places * factor / 2, printed / 100) * 1.000001:
            return None
    return "引文裡這個數字的單位對不上" if seen else "引文裡沒有這個數字"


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


def _turn(result, low, high, target):
    """The value of one assumption at which ``result`` reaches ``target``, or ``None``.

    Exact when the result is linear in the assumption or in its reciprocal; otherwise searched for
    between ``low`` and ``high``.
    """
    a, b = result(low), result(high)

    def reaches(x):
        try:
            return abs(result(x) - target) <= 1e-7 * max(abs(a), abs(b), abs(target))
        except (_Problem, OverflowError):
            return False

    if a == b:
        return None
    share = (target - a) / (b - a)
    guesses = [low + share * (high - low)]
    if low * high > 0 and 1 / low + share * (1 / high - 1 / low):
        guesses.append(1 / (1 / low + share * (1 / high - 1 / low)))
    if (a - target) * (b - target) < 0:
        near, far = low, high
        for _ in range(80):
            x = (near + far) / 2
            try:
                near, far = (x, far) if (result(x) - target) * (a - target) > 0 else (near, x)
            except (_Problem, OverflowError):
                break
        guesses.append(near)
    return next(filter(reaches, guesses), None)


def _compute(tree, fixed, assumed, threshold, problems):
    """The result, its range, the assumption that moves it most, and what it takes to cross the threshold."""
    middle = {**fixed, **{r["key"]: r["mid"] for r in assumed}}
    ends = {r["key"]: (r["low"], r["high"]) for r in assumed if r["low"] != r["high"]}
    if len(ends) > _LIMIT:
        raise _Problem(f"假設超過 {_LIMIT} 個，無法列出範圍")
    cases = [middle, *(middle | dict(zip(ends, corner)) for corner in product(*ends.values()))]
    reached = [_value(tree, case) for case in cases]
    alone = {key: sorted(_value(tree, middle | {key: end}) for end in pair) for key, pair in ends.items()}
    if not all(map(isfinite, [*reached, *(v for pair in alone.values() for v in pair)])):
        raise _Problem("結果大到無法計算")
    divisors = [n.right for n in ast.walk(tree) if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div)]
    if any(len({_value(d, case) > 0 for case in cases}) > 1 for d in divisors):
        problems.append("除數在假設範圍內會經過零，範圍不可靠")
    problems += [f"{r['key']} 的中間值不在低與高之間" for r in assumed if not min(r["low"], r["high"]) <= r["mid"] <= max(r["low"], r["high"])]
    result, turns = {"low": min(reached), "mid": reached[0], "high": max(reached)}, []
    for key, pair in ends.items():
        value = _turn(lambda x, key=key: _value(tree, middle | {key: x}), *map(float, pair), threshold)
        if value is not None and isfinite(value):
            turns.append({"key": key, "value": value, "inside": min(pair) <= value <= max(pair)})
    # The one that has to move least, as a share of the distance its author allowed, comes first.
    room = {t["key"]: abs(t["value"] - middle[t["key"]]) / (max(abs(end - middle[t["key"]]) for end in ends[t["key"]]) or 1) for t in turns}
    turns.sort(key=lambda t: (not t["inside"], room[t["key"]]))
    settled = not result["low"] <= threshold <= result["high"]
    return result, max(alone, key=lambda key: alone[key][1] - alone[key][0], default=None), {
        "side": "above" if result["mid"] >= threshold else "below",
        "status": "settled" if settled else "open" if any(t["inside"] for t in turns) else "joint", "turns": turns}


def _one(number, row, quotes):
    problems, result, top, verdict = [], None, None, None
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
        result, top, verdict = _compute(tree, {r["key"]: r["value"] for r in row["disclosed"]}, row["assumed"], row["threshold"], problems)
    except (_Problem, OverflowError, RecursionError) as exc:
        problems.append(str(exc) if isinstance(exc, _Problem) else "算式無法計算")
    problems += [f"{r['key']} 沒有寫為何這樣假設" for r in row["assumed"] if not r["reason"]]
    if not row["threshold_basis"]:
        problems.append("門檻沒有寫依據")
    if not row["assumed"] and not unverified:
        problems.append("沒有任何假設，這是計算，不是推估")
    name = re.sub(r"^\[?S\d{1,2}\]?\s*[：:、.]?\s*", "", row["name"]) or row["name"]  # Models often number the name themselves.
    return {"id": f"S{number}", "name": name, "unit": row["unit"], "result": result, "formula": row["formula"],
            "disclosed": disclosed, "assumed": row["assumed"], "unverified": unverified, "most_sensitive": top,
            **{k: row[k] for k in ("threshold", "threshold_basis", "if_above", "if_below")}, "verdict": verdict, "problems": problems}


def compute(rows, packet):
    """Work out every estimate, in order: the first is ``S1``. An input may also come from the announcement itself."""
    quotes = {ANNOUNCEMENT: packet.get("event_text")} | {str(r["id"]): r.get("quote") for r in packet.get("evidence", ())}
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
    return [(v, kind, number < 0) for number, unit in pairs for _, v, kind, _ in native_check.figures(f"{abs(number):.10f}{unit}")]


def _close(shown, known, allowed):
    """``shown`` prints one of ``known``. A loss may be written without its sign, never a gain with one."""
    minus = re.search(r"-\s?\d", shown)
    return any(kind == k and (negative or not minus) and abs(value - v) <= allowed(step * 0.500001, 0.05 * v)
               for _, value, kind, step in native_check.figures(shown) for v, k, negative in known)


def _gives(row, shown):
    """The estimate has this figure as a result, threshold, turning point or input. Prose rounds, so 5% is allowed."""
    units = {r["key"]: r["unit"] for r in row["assumed"]}
    return _close(shown, _figures(*((v, row["unit"]) for v in [row["threshold"], *(row["result"] or {}).values()]),
                                  *((t["value"], units[t["key"]]) for t in (row["verdict"] or {"turns": ()})["turns"]),
                                  *((r["value"], r["unit"]) for r in (*row["disclosed"], *row["unverified"])),
                                  *((r[k], r["unit"]) for r in row["assumed"] for k in ("low", "mid", "high"))), max)


def _is_result(row, shown):
    """The figure is the estimate's middle result at the precision shown, and near it."""
    return bool(row["result"]) and _close(shown, _figures((row["result"]["mid"], row["unit"])), min)


def _starts_from(row, working):
    """The working to the left of an equals sign uses this estimate's result, as in 「600÷109＝5.5 倍」."""
    numbers = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", working)]
    return any(v and abs(n - abs(v)) <= 0.05 * abs(v) for v in (row["result"] or {}).values() for n in numbers)


def trace(text, shown, rows):
    """How a figure in the prose relates to the estimates: ``(status, ids)``.

    ``matched`` when the text beside it cites an estimate that gives it or that it is worked out from,
    ``differs`` when an estimate is cited right after it and gives something else, ``unmarked`` when it
    equals a result and nothing says so, else ``None``.
    """
    by_id, claimed, figure = {r["id"]: r for r in rows}, [], r"(?<![\d.])" + re.escape(shown)
    for line in native_check._text(text).split("\n"):
        for clause in re.split(r"[。;!?]", re.sub(r"\s+", " ", line)):
            if not re.search(figure, clause):
                continue
            near, working = [i for i in dict.fromkeys(CITED.findall(clause)) if i in by_id], re.search(r"([^=]*)=\s?約?\s?" + figure, clause)
            hits = ([i for i in near if _gives(by_id[i], shown)] or [i for i in near if working and _starts_from(by_id[i], working[1])]
                    or [i for i in dict.fromkeys(CITED.findall(line)) if i in by_id and _is_result(by_id[i], shown)])
            if hits:
                return "matched", hits
            claimed += [i for i in re.findall(figure + r"\D{0,8}?(S\d{1,2})(?!\d)", clause) if i in by_id]
    if claimed:
        return "differs", list(dict.fromkeys(claimed))
    same = [r["id"] for r in rows if _is_result(r, shown)]
    return ("unmarked", same) if same else (None, [])


def shared(rows):
    """Assumptions that decide two or more estimates: ``(assumption, estimates)``. If one is wrong, all of those are."""
    groups = {}
    for row in rows:
        if row["most_sensitive"]:
            top = next(r for r in row["assumed"] if r["key"] == row["most_sensitive"])
            groups.setdefault((top["name"], top["low"], top["mid"], top["high"]), (top, []))[1].append(row)
    return [group for group in groups.values() if len(group[1]) > 1]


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


def _guess(r, turns, settled, rows):
    """One assumption: its range, how far it has to go to change the conclusion, why, and what would replace it."""
    low, high = sorted((r["low"], r["high"]))
    turn = turns.get(r["key"])
    if settled or low == high:
        flips = ""
    elif turn and turn["inside"]:
        flips = f"**到 {_unit(show(turn['value'], 3), r['unit'])}就翻案。**"
    else:
        flips = "在這個範圍內單靠它翻不了案。"
    return _input(r, _span(low, r["mid"], high, r["unit"]), flips + f"理由：{mark(r['reason'], rows)}"
                  + f"　要查：{mark(r['replace_with'], rows)}" * bool(r["replace_with"]))


def _reading(row):
    """What the estimate allows a reader to conclude."""
    verdict, now, other = row["verdict"], row["if_below"], row["if_above"]
    side, opposite = "低於", "高於"
    if verdict["side"] == "above":
        side, opposite, now, other = opposite, side, other, now
    if verdict["status"] == "settled":
        return f"所有假設同時取上下限，結果都{side}門檻，結論不受這些假設影響：{now}"
    inside = [t["key"] for t in verdict["turns"] if t["inside"]]
    if inside:
        return f"還不能下定論。中間值{side}門檻：{now}　但 {'、'.join(inside)} {'各自' * (len(inside) > 1)}在假設範圍內就會翻案：{other}　先查 {inside[0]}。"
    return f"中間值{side}門檻：{now}　單獨變動一個假設翻不了案，要幾個同時偏向{opposite}門檻的一邊才會：{other}"


def markdown(rows):
    """One block per estimate. Inputs with a source and assumptions are listed apart."""
    out = []
    for top, group in shared(rows):
        flips = [f"到 {_unit(show(t['value'], 3), top['unit'])}時 {r['id']} 翻案" for r in group for t in r["verdict"]["turns"]
                 if t["inside"] and r["verdict"]["status"] != "settled" and t["key"] == r["most_sensitive"]]
        out.append(f"- 共用假設　{'、'.join(r['id'] for r in group)} 影響最大的都是「{top['name']}」，它錯了會一起錯。" + ("，".join(flips) + "。") * bool(flips)
                   + f"先查：{top['replace_with']}" * bool(top["replace_with"]))
    out += [""] * bool(out)
    for row in rows:
        verdict = row["verdict"] or {"turns": [], "status": None}
        out += [f"### 【{TAG} {row['id']}】{row['name']}", "", f"**{outcome(row)}**", "", f"算式　{_formula(row['formula'])}", ""]
        if row["disclosed"]:
            out += ["有揭露依據的輸入", ""]
            out += [_input(r, _span(*[r["value"]] * 3, r["unit"]), f"[{r['evidence_id'].strip('[] ')}]「{r['quote']}」") for r in row["disclosed"]] + [""]
        if row["assumed"] or row["unverified"]:
            out += ["假設的輸入", ""]
            out += [_guess(r, {t["key"]: t for t in verdict["turns"]}, verdict["status"] in ("settled", None), rows) for r in row["assumed"]]
            out += [_input(r, _span(*[r["value"]] * 3, r["unit"]), f"模型寫成已揭露，但{r['problem']}，所以列在這裡。") for r in row["unverified"]] + [""]
        out += [f"門檻　{_unit(show(row['threshold']), row['unit'])}。{mark(row['threshold_basis'], rows)}", ""]
        if row["verdict"]:
            out += [f"判讀　{mark(_reading(row), rows)}", ""]
        out += [f"- 程式提醒　{p}。" for p in row["problems"]] + [""] * bool(row["problems"])
    return out
