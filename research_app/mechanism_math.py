"""A bounded measurement language. Python's parser supplies syntax only.

The interpreter below only visits typed arithmetic nodes. A row value cannot
escape its aggregate, and a period total cannot be aggregated a second time.
"""

import ast
import itertools
import re
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from typing import Annotated, Literal

from pydantic import Field

from .earnings import EarningsError
from .schema import Schema
from .settlement_math import _fmt, _number

Symbol = Literal["A", "B", "C", "D", "E", "F"]
Label = Annotated[str, Field(min_length=1, max_length=20)]
Formula = Annotated[str, Field(min_length=1, max_length=128)]
Unit = tuple[tuple[str, int], ...]


class Input(Schema):
    symbol: Symbol
    label: Label
    unit: Label
    kind: Literal["row", "shared", "literal"]
    quote: Annotated[str, Field(min_length=2, max_length=96)]


class Constraint(Schema):
    left: Symbol
    op: Literal["le", "requires"]
    right: Symbol


def dimension(unit: str) -> Unit:
    if unit == "比值":
        return ()
    atoms = unit.split("/")
    if (
        len(atoms) > 2
        or len(set(atoms)) != len(atoms)
        or any(
            not re.fullmatch(r"[A-Za-z\u4e00-\u9fff]{1,10}", u)
            or u in ("比值", "百分點", "百分比", "未知", "無", "待定")
            for u in atoms
        )
    ):
        raise EarningsError("輸入單位請用單一量綱、單價如元/件，或填比值。")
    return tuple(sorted((u, 1 if i == 0 else -1) for i, u in enumerate(atoms)))


def display(unit: Unit) -> str:
    if not unit:
        return "比值"
    top = "·".join(u for u, n in unit for _ in range(n)) or "純量"
    bottom = "·".join(u for u, n in unit for _ in range(-n))
    if "·" in bottom:
        bottom = f"（{bottom}）"
    return top + ("／" + bottom if bottom else "")


def combine(a: Unit, b: Unit, sign: int) -> Unit:
    counts = Counter(dict(a))
    for k, v in b:
        counts[k] += sign * v
    return tuple(sorted((u, n) for u, n in counts.items() if n))


@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple["Expr", ...]
    unit: Unit
    level: str

    def render(self, labels=None):
        if not self.args:
            return labels[self.op] if labels else self.op
        parts = [x.render(labels) for x in self.args]
        if self.op in ("+", "-", "*", "/"):
            return "(" + self.op.join(parts) + ")"
        return self.op + "(" + ",".join(parts) + ")"

    def walk(self):
        yield self
        for x in self.args:
            yield from x.walk()


_BINARY = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}
_AGGREGATES = {"SUM", "MEAN", "PEAK"}
_ARITY = {
    "SUM": 1,
    "MEAN": 1,
    "PEAK": 1,
    "POS": 1,
    "MIN": 2,
    "MAX": 2,
    "GT": 3,
    "GE": 3,
}


def parse(source: str, inputs: dict[str, Input]) -> Expr:
    if len(source) > 128 or not re.fullmatch(r"[A-Z (),+*/-]+", source):
        raise EarningsError(
            "只能使用大寫欄位、四則運算與支援的函數。常數須由原文綁定。"
        )
    try:
        raw = ast.parse(source, mode="eval").body
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise EarningsError("算式語法有誤，請檢查括號和參數。") from exc

    def build(node, depth):
        if depth > 10:
            raise EarningsError("算式超過十層，請拆成更直接的指標。")
        if isinstance(node, ast.Name) and node.id in inputs:
            col = inputs[node.id]
            return Expr(
                node.id,
                (),
                dimension(col.unit),
                "row" if col.kind == "row" else "fixed",
            )
        if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
            op = _BINARY[type(node.op)]
            children = [node.left, node.right]
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and not node.keywords
            and _ARITY.get(node.func.id) == len(node.args)
        ):
            op, children = node.func.id, node.args
        else:
            raise EarningsError("算式含未宣告的欄位、運算或不正確的參數數目。")
        args = tuple(build(x, depth + 1) for x in children)
        first = args[0]
        if op in _AGGREGATES:
            if first.level != "row":
                raise EarningsError(
                    "合計、平均或峰值只能作用於逐列資料，不能重複彙總。"
                )
            return Expr(op, args, first.unit, "period")
        levels = {x.level for x in args} - {"fixed"}
        if len(levels) > 1:
            raise EarningsError("不可混算單列與整期數量。請先對齊彙總層級。")
        level = next(iter(levels), "fixed")
        if op in ("*", "/"):
            if op == "/" and level == "row":
                raise EarningsError("請先彙總再相除。逐列平均比率尚未支援。")
            unit = combine(first.unit, args[1].unit, 1 if op == "*" else -1)
        else:
            if any(x.unit != first.unit for x in args[:2]):
                raise EarningsError("加減、取極值或門檻比較的單位必須一致。")
            unit = args[-1].unit
        return Expr(op, args, unit, level)

    expr = build(raw, 1)
    if expr.level != "period":
        raise EarningsError("算式必須產生整期的單一數值，請用 SUM、MEAN 或 PEAK 彙總。")
    if sum(1 for _ in expr.walk()) > 40:
        raise EarningsError("算式含太多運算項。")
    return expr


def evaluate(expr, rows, audit=None):
    """Interpret an already checked tree with exact rational arithmetic."""

    def visit(node, row):
        op = node.op
        if not node.args:
            return rows[row][op]
        if op in _AGGREGATES:
            values = [visit(node.args[0], i) for i in range(len(rows))]
            result = max(values) if op == "PEAK" else sum(values, Fraction())
            if op == "MEAN":
                result /= len(rows)
            if audit is not None:
                audit[node.render()] = _fmt(result)
            return result
        values = [visit(child, row) for child in node.args]
        a = values[0]
        if op == "POS":
            return max(a, Fraction())
        b = values[1]
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if b <= 0:
                raise EarningsError("分母 " + node.args[1].render() + " 必須大於零。")
            if audit is not None:
                audit["分母 " + node.args[1].render()] = _fmt(b)
            return a / b
        if op == "MIN":
            return min(a, b)
        if op == "MAX":
            return max(a, b)
        if op in ("GT", "GE"):
            return values[2] if (a > b or (op == "GE" and a == b)) else Fraction()
        raise EarningsError("不支援的運算。")

    return visit(expr, 0)


class Compiled:
    def __init__(self, variables, constraints, formula, proxy, constants):
        self.columns = {v.symbol: v for v in variables}
        if len(variables) != len(self.columns) or len(
            {v.label for v in variables}
        ) != len(variables):
            raise EarningsError("欄位代號與名稱須分別唯一。")
        self.constraints = constraints
        self.constants = constants
        self.shared = {v.symbol for v in variables if v.kind == "shared"}
        self.row = {v.symbol for v in variables if v.kind == "row"}
        for bound in constraints:
            a, b = bound.left, bound.right
            if (
                a == b
                or a not in self.columns
                or b not in self.columns
                or (bound.op == "le" and self.columns[a].unit != self.columns[b].unit)
            ):
                raise EarningsError(
                    "限制須引用不同的已宣告欄位。大小比較須使用相同單位。"
                )
        self.primary = parse(formula, self.columns)
        self.proxy = parse(proxy, self.columns)
        used = {
            x.op
            for expr in (self.primary, self.proxy)
            for x in expr.walk()
            if not x.args
        }
        if used != set(self.columns):
            raise EarningsError("請移除未用於主指標或對照的欄位。")
        if self.primary == self.proxy:
            raise EarningsError("兩個算式完全相同，請提供真正不同的比較口徑。")

    def feasible(self, row):
        return all(
            row[b.left] <= row[b.right]
            if b.op == "le"
            else (not row[b.left] or row[b.right] > 0)
            for b in self.constraints
        )

    def rows(self, data, fixed):
        columns = {"id", *self.shared, *self.row}
        if len({r["id"] for r in data if "id" in r}) != len(data):
            raise EarningsError("每期需提供唯一的明細代號。")
        rows = []
        for r in data:
            if set(r) != columns or len(r["id"]) > 64:
                raise EarningsError("每列只接受明細代號和本算式的輸入欄位。")
            row = {
                **self.constants,
                **{k: _number(v) for k, v in r.items() if k != "id"},
            }
            for key in self.shared:
                if fixed.setdefault(key, row[key]) != row[key]:
                    raise EarningsError(f"共用參數 {key} 在所有明細和兩期都須固定。")
            if not self.feasible(row):
                raise EarningsError("明細違反欄位間的大小或連動限制。")
            rows.append(row)
        return rows


def _scenarios(program):
    # A finite, deterministic search. Never infer plausible magnitudes from a model.
    anchors = {}
    for key, value in program.constants.items():
        anchors.setdefault(program.columns[key].unit, []).append(value)

    def levels(k):
        values = {Fraction(x) for x in (0, 1, 2, 3)}
        for x in anchors.get(program.columns[k].unit, []):
            # Include the boundary itself and totals crossing it in a two-row cohort.
            values.update((max(Fraction(), x - 1), x, x + 1))
            if x.denominator == 1:
                values.update((x // 2, x // 2 + 1))
        return sorted(map(Fraction, values), key=lambda x: (x == 0, x))

    varying = sorted(program.row)
    for n in (1, 2):
        for seed in (2, 1):
            base = {k: Fraction(seed) for k in varying}
            fixed = {
                **program.constants,
                **{k: Fraction(i + 2) for i, k in enumerate(sorted(program.shared))},
            }
            for i, a in enumerate(varying):
                for b in varying[i:]:
                    for x in levels(a):
                        for y in levels(b) if a != b or n > 1 else [x]:
                            rows = [{**base, **fixed} for _ in range(n)]
                            rows[0][a] = x
                            rows[-1][b] = y
                            yield rows


def _key(rows):
    return tuple(tuple(sorted(row.items())) for row in rows)


def _exchange(program, seen, tested):
    """Hold each column's multiset fixed, changing only one column's pairing.

    Enumerate complementary rows on a few small grids. A one-bit flip exchanges
    one field between the two rows. Check feasibility after each exchange too.
    The grid shares both its evaluation budget and cache with the first pass.
    """
    keys = sorted(program.row)
    fixed = {
        **program.constants,
        **{k: Fraction(i + 2) for i, k in enumerate(sorted(program.shared))},
    }
    result = {"status": "unresolved", "tested": tested, "search": "exchange"}
    for lo, hi in ((0, 1), (1, 2), (0, 3), (1, 3)):
        past = {}
        for mask in range(1 << len(keys)):
            rows = [dict(fixed), dict(fixed)]
            for i, key in enumerate(keys):
                side = (mask >> i) & 1
                rows[side][key] = Fraction(hi)
                rows[1 - side][key] = Fraction(lo)
            if not all(program.feasible(r) for r in rows):
                continue
            index = _key(rows)
            if index not in seen:
                if len(seen) >= 1024:
                    return result
                seen[index] = _measure(program, rows)
                result["tested"] += int(seen[index] is not None)
            pair = seen[index]
            if pair is None:
                continue
            past[mask] = pair
            for i, key in enumerate(keys):
                other = past.get(mask ^ (1 << i))
                if not other:
                    continue
                if other[1] == pair[1] and other[2] != pair[2]:
                    return _witness("missed", result["tested"], other, pair) | {
                        "search": "exchange",
                        "exchanged": key,
                    }
    return result


def _measure(program, rows):
    try:
        y = evaluate(program.primary, rows)
        x = evaluate(program.proxy, rows)
    except EarningsError:
        return None
    return rows, x, y


def stress(program, *, exchange=True):
    """Find a changing target at constant proxy, or a strict reversal.

    Group by identical row count. All shared parameters are kept fixed.
    A bounded miss is deliberately not reported as proof of equivalence.
    """
    by_proxy = {}
    by_target = {}
    seen = {}
    missed = vanished = opposite = size = None
    tested = 0
    for rows in _scenarios(program):
        key = _key(rows)
        if key in seen or not all(program.feasible(r) for r in rows):
            continue
        if len(seen) >= 1024:
            break
        pair = seen[key] = _measure(program, rows)
        if pair is None:
            continue
        tested += 1
        _, x, y = pair
        n = len(rows)
        other = by_proxy.setdefault((n, x), pair)
        if other[2] != y and not missed:
            missed = (other, pair)
        other = by_target.setdefault((n, y), pair)
        if other[1] != x and not vanished:
            vanished = (other, pair)
    if len({x for _, x in by_proxy}) < 2 or len({y for _, y in by_target}) < 2:
        return {"status": "flat", "tested": tested}
    if missed:
        return _witness("missed", tested, *missed)
    # With ties collapsed, an adjacent inversion witnesses any strict reversal
    # in the sampled set. No quadratic enumeration of pairs is needed.
    ordered = sorted(by_proxy.items())
    for ((n, _), a), ((m, _), b) in itertools.pairwise(ordered):
        if n != m:
            continue
        if a[2] > b[2]:
            opposite = (a, b)
            break
        if (
            program.primary.unit == program.proxy.unit
            and a[2] - b[2] != a[1] - b[1]
            and not size
        ):
            size = (a, b)
    for status, pair in (
        ("opposite", opposite),
        ("vanished", vanished),
        ("magnitude", size),
    ):
        if pair:
            return _witness(status, tested, *pair)
    if exchange and len(program.row) > 1 and len(seen) < 1024:
        return _exchange(program, seen, tested)
    return {"status": "unresolved", "tested": tested}


def _witness(status, tested, before, after):
    def snapshot(pair):
        rows, x, y = pair
        return {
            "rows": [{k: _fmt(v) for k, v in r.items()} for r in rows],
            "primary": str(y),
            "proxy": str(x),
        }

    return {
        "status": status,
        "tested": tested,
        "baseline": snapshot(before),
        "current": snapshot(after),
    }


def degree(expr, symbol):
    """0 = independent, 1 = affine, 2 = not certified on the full nonnegative axis."""
    if not expr.args:
        return int(expr.op == symbol)
    children = [degree(child, symbol) for child in expr.args]
    if not any(children):
        return 0
    if expr.op in ("+", "-", "SUM", "MEAN"):
        return max(children)
    if expr.op == "*":
        return min(2, sum(children))
    if expr.op == "/" and not children[1]:
        return children[0]
    if expr.op in ("GT", "GE") and not any(children[:2]):
        return children[2]
    # Variable divisors, gates and piecewise maxima are not globally affine.
    return 2


def break_even(program, current, baseline):
    """Prove affine dependence first. Only then recover coefficients by substitution."""
    constrained = {key for c in program.constraints for key in (c.left, c.right)}
    results = []
    for symbol in sorted(program.shared - constrained):
        if degree(program.primary, symbol) != 1:
            continue

        def delta(value, key=symbol):
            def at(rows):
                return evaluate(
                    program.primary, [r | {key: Fraction(value)} for r in rows]
                )

            return at(current) - at(baseline)

        intercept = delta(0)
        slope = delta(1) - intercept
        if not slope:
            continue
        root = -intercept / slope
        if root < 0:
            continue
        variable = program.columns[symbol]
        results.append(
            {
                "symbol": symbol,
                "label": variable.label,
                "unit": variable.unit,
                "slope": str(slope),
                "intercept": str(intercept),
                "exact": str(root),
                "value": _fmt(root),
                "above": "upper" if slope > 0 else "lower",
            }
        )
    return results
