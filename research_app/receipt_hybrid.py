"""Protect an open first proposal. Only the second call sees synthetic ledger pairs."""

from fractions import Fraction
from functools import cache
from itertools import product

from pydantic import Field

from . import contrast
from . import receipt_alternatives as extra
from . import receipt_inquiry as base
from .adapters import AdapterError
from .earnings import EarningsError

FREE = extra.CHALLENGE.replace(
    "最多兩個符合商業實務、彼此不同的", "最多一個符合商業實務的"
)
GUIDED = (
    FREE
    + """
contrasts 為純合成明細對。欄位依 fields 順序。每對的左、右明細有差別，現有每一式在兩側卻都算出同額，totals 依 existing 順序。有哪些合理而未明定的條款能讓兩側金額不同？優先考慮這種缺口。若對照不合實務或沒有對照，請自由補提更可信的解讀。不要為了分出差別杜撰條件，不得把合成數值當實績。"""
)


class One(extra.Extra):
    rules: list[base.Rule] = Field(max_length=1)


def _pairs(width):
    """Change one column at a time. Never compare a batch to a row permutation."""
    for col in range(width):
        for i in range(6):
            x = tuple(1 + (j + i) % 3 for j in range(width))
            y = tuple(1 + (2 * j + i + 1) % 3 for j in range(width))

            def changed(row, v, col=col):
                return row[:col] + (v,) + row[col + 1 :]

            a, b = changed(x, 1), changed(y, 3)
            yield "單欄增加", col, (a,), (changed(a, 2 + i % 2),)
            yield "總量不變，重新分配", col, (a, b), (changed(a, 2), changed(b, 2))
            swap = (changed(a, 3), changed(b, 1))
            if sorted((a, b)) != sorted(swap):
                yield "兩列互換一欄", col, (a, b), swap
    # Equal-column controls can reveal a cutoff hidden by the positive probes.
    for col in range(width):
        for x, y in product((1, 2), repeat=2):
            row = (x,) * width
            yield "單欄增加", col, (row,), (row[:col] + (x + y,) + row[col + 1 :],)


def _evaluate(expr, keys, rows):
    return base.math.evaluate(
        expr, [dict(zip(keys, map(Fraction, row), strict=True)) for row in rows]
    )


def contrasts(report, p):
    """Return at most two concrete pairs. There is no target formula in the packet."""
    trees = base.compile_rules(contrast.event_body(report), p)
    keys = [f.symbol for f in p.fields]

    @cache
    def signature(rows):
        try:
            return tuple(base.exact(_evaluate(x, keys, rows)) for x in trees.values())
        except EarningsError:
            return None

    # Select a compact representative of each kind and column. Favor informative
    # nonzero predictions and distinct types of interventions before small inputs.
    options = {}
    for action, col, left, right in _pairs(len(keys)):
        values = signature(left)
        if not values or values != signature(right):
            continue
        cost = (
            values.count("0"),
            -len(set(values)),
            sum(map(sum, left + right)),
            left,
            right,
        )
        key = action, col
        if key not in options or cost < options[key][0]:
            options[key] = (cost, values)
    out = []
    while options and len(out) < 2:

        def order(key):
            action, col = key
            return (
                any(r["change"] == action for r in out),
                any(r["column"] == keys[col] for r in out),
                *options[key][0],
                key,
            )

        action, col = min(options, key=order)
        (_, _, _, left, right), values = options.pop((action, col))
        out.append(
            {
                "change": action,
                "column": keys[col],
                "left": [list(r) for r in left],
                "right": [list(r) for r in right],
                "totals": list(values),
            }
        )
    return out


def packet(report, p, *, guided):
    data = extra.packet(report, p, challenge=True)
    if guided:
        data["contrasts"] = contrasts(report, p)
    return {"instruction": GUIDED if guided else FREE, "data": data}


def separates(report, p, examples):
    """Only report successful distinctions. A synthetic split does not imply truth."""
    trees = base.compile_rules(contrast.event_body(report), p)
    expr = trees["K" + str(len(p.rules))]
    keys = [f.symbol for f in p.fields]
    splits = []
    for i, pair in enumerate(examples, 1):
        try:
            a, b = (
                base.exact(_evaluate(expr, keys, pair[k])) for k in ("left", "right")
            )
        except EarningsError:
            continue
        if a != b:
            splits.append({"pair": i, "left": a, "right": b})
    return splits


def step(report, p, adapter, *, guided):
    if len(p.rules) >= 6:
        raise EarningsError("候選已滿六項。")
    if not callable(getattr(adapter, "_generate", None)):
        raise EarningsError("尚未設定模型，仍可手動編輯提案。")
    request = packet(report, p, guided=guided)
    current = extra.Candidates(**p.model_dump())
    try:
        answer = One.model_validate(
            adapter._generate(One, request["instruction"], request["data"])
        )
    except (AdapterError, ValueError, TypeError, OSError) as exc:
        raise EarningsError("未收到有效的單項補提。") from exc
    issues = []
    if answer.rules:
        proposed = current.model_copy(update={"rules": current.rules + answer.rules})
        try:
            base.compile_rules(request["data"]["event"], proposed)
        except EarningsError as exc:
            issues.append(str(exc))
        else:
            current = proposed
    examples = request["data"].get("contrasts", [])
    added = len(current.rules) > len(p.rules)
    return current, {
        "added": added,
        "skipped": issues,
        "contrasts": examples,
        "splits": separates(report, current, examples) if added and examples else [],
    }


def extend(report, p, adapter, *, guided=True):
    """Two stateless calls. The second cannot displace a successful first addition."""
    if len(p.rules) > 4:
        raise EarningsError("兩次補提只接受二至四項首稿。")
    first, a = step(report, p, adapter, guided=False)
    try:
        final, b = step(report, first, adapter, guided=guided)
    except EarningsError as exc:
        final = first
        b = {"added": False, "skipped": [str(exc)], "contrasts": [], "splits": []}
    return {
        "proposal": final.model_dump(),
        "added": len(final.rules) - len(p.rules),
        "skipped": a["skipped"] + b["skipped"],
        "steps": [a, b],
    }
