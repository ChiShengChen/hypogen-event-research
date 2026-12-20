"""Read-only synthesis from entered bills or a server-replayed failed shortlist."""

from pydantic import Field

from . import contrast
from . import receipt_free_rebuild as free
from . import receipt_inquiry as live
from . import receipt_probe as probe
from . import receipt_rebuild as repair
from . import receipt_synthesis as synthesis
from .earnings import EarningsError
from .schema import Schema
from .settlement_math import _number


class Bill(live.Batch):
    amount: live.Cell


class Evidence(Schema):
    fields: list[live.Column] = Field(min_length=1, max_length=6)
    bills: list[Bill] = Field(min_length=1, max_length=12)


class Recovery(Schema):
    session: probe.Joint | repair.Request


def observed(report, body):
    event = contrast.event_body(report)
    symbols = {f.symbol for f in body.fields}
    labels = {f.label for f in body.fields}
    if len(symbols) != len(body.fields) or len(labels) != len(body.fields):
        raise EarningsError("欄位代號及名稱不可重複。")
    if any(f.label not in event or not contrast._key(f.label) for f in body.fields):
        raise EarningsError("欄位名稱必須逐字取自本版公告。")
    known = []
    seen = {}
    ids = set()
    for bill in body.bills:
        if bill.id in ids:
            raise EarningsError("單號不可重複，同一單號的明細請放在一起。")
        ids.add(bill.id)
        if any(set(x) != symbols for x in bill.rows):
            raise EarningsError("明細必須逐列包含所有指定欄位。")
        rows = repair.old._values(bill.rows)
        amount = _number(bill.amount)
        signature = tuple(sorted(tuple(sorted(r.items())) for r in rows))
        if signature in seen and seen[signature] != amount:
            raise EarningsError("相同明細出現不同金額，請確認條款、單位與結算期間。")
        seen[signature] = amount
        known.append((rows, amount))
    return known


def wording(t, labels):
    if not t.args:
        return "「" + labels[t.op] + "」"
    args = [wording(a, labels) for a in t.args]
    if t.op in ("+", "-", "*"):
        return "（" + {"+": " 加 ", "-": " 減 ", "*": " 乘 "}[t.op].join(args) + "）"
    if t.op in ("MIN", "MAX"):
        return (
            "取" + ("低" if t.op == "MIN" else "高") + "值（" + "、".join(args) + "）"
        )
    if t.op in ("GE", "GT"):
        return (
            "（若"
            + args[0]
            + (" ≥ " if t.op == "GE" else " > ")
            + args[1]
            + "，計入"
            + args[2]
            + "，否則為零）"
        )
    return (
        {"SUM": "逐列加總", "PEAK": "取單列最高值", "POS": "負值歸零"}[t.op]
        + "（"
        + args[0]
        + "）"
    )


def example(fields, trees):
    """Show a computed difference only, never an observed amount or a new request."""
    if len(trees) != 2:
        return None
    candidates = []
    for batch in synthesis.examples(fields):
        if any(0 in row.values() for row in batch):
            continue
        try:
            amounts = [live.exact(live.math.evaluate(t, batch)) for t in trees]
        except EarningsError:
            continue
        if amounts[0] != amounts[1]:
            rows = [{k: live.exact(v) for k, v in r.items()} for r in batch]
            candidates.append({"rows": rows, "amounts": amounts})
    return min(candidates, key=lambda x: len(x["rows"]), default=None)


def inspect(report, body):
    if isinstance(body, Evidence):
        fields = body.fields
        known = observed(report, body)
        result = synthesis.search(fields, known)
    else:
        game, known = free._prepare(report, body.session)
        fields = game.p.fields
        _, local = repair.propose(report, game, known)
        result = synthesis.search(
            fields, known, references=list(game.trees.values()), incumbents=local
        )
    cols = synthesis.columns(fields)
    names = {f.symbol: f.label for f in fields}
    trees = []
    proposals = []
    for f, source in zip(result.selected, result.origins, strict=True):
        tree = live.math.parse(f, cols)
        amounts = [live.math.evaluate(tree, r) for r, _ in known]
        if tree.unit != synthesis.MONEY or amounts != [v for _, v in known]:
            raise EarningsError("試算金額未通過複核。")
        trees.append(tree)
        proposals.append(
            {
                "formula": f,
                "origin": source,
                "explanation": wording(tree, names),
                "amounts": [live.exact(v) for v in amounts],
            }
        )
    return {
        "state": "review" if proposals else "no_fit",
        "programs": result.programs,
        "distinct": len(result.pool),
        "capped": result.truncated,
        "proposals": proposals,
        "example": example(fields, trees),
        "notice": "僅在目前明細上吻合，仍應核對合約原文與適用期間。搜尋有上限，不會寫入原清單。",
    }
