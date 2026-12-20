"""Read-only synthesis from entered bills or a server-replayed failed shortlist."""

from pydantic import Field

from . import contrast
from . import receipt_composition as composition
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


def _terms(t, labels):
    """Render common row-level pricing and threshold clauses without nested brackets."""
    if t.op != "SUM":
        return wording(t, labels)

    def phrase(x):
        if not x.args:
            return "「" + labels[x.op] + "」"
        if x.op == "POS" and x.args[0].op == "-":
            a, b = x.args[0].args
            return f"{phrase(a)}超過{phrase(b)}的部分"
        if x.op in ("MIN", "MAX"):
            a, b = x.args
            kind = "較低" if x.op == "MIN" else "較高"
            return f"{phrase(a)}與{phrase(b)}中的{kind}值"
        if x.op == "*" and all(n.op not in ("GE", "GT") for n in x.args):
            a, b = x.args
            return f"{phrase(a)}乘以{phrase(b)}"
        if x.op in ("GE", "GT"):
            a, b, value = x.args
            operator = "大於或等於" if x.op == "GE" else "大於"
            return f"若{phrase(a)}{operator}{phrase(b)}，計入{phrase(value)}，否則計零"
        return wording(x, labels)

    row = t.args[0]
    if row.op == "+":
        return (
            "逐列計算以下兩項並加總。第一項為"
            + phrase(row.args[0])
            + "。第二項為"
            + phrase(row.args[1])
            + "。"
        )
    return "逐列計算後加總。每列按以下方式計算。" + phrase(row) + "。"


def _reason(selected, task):
    if len(selected) < 2:
        return "只有一個保留的試案，其他可能的解釋仍待查證。" if selected else ""
    first, second = (x["features"] for x in selected)
    weights = composition.parameters()[task]
    # Group additive contributions to the actual difference, not probabilities.
    labels = {
        "彙總層級與計費方式": (
            "root_sum",
            "root_peak",
            "rollups",
            "peaks",
            "total_rate",
        ),
        "欄位涵蓋與重複使用": (
            "complete",
            "missing",
            "reused",
            "novel_repeat",
            "gate_reuse",
        ),
        "門檻、上下限和運算項數": ("caps", "comparisons", "floor", "nodes", "product"),
        "生成來源與原始順位": (
            "routes",
            "local",
            "grammar",
            "splice",
            "clause",
            "scope",
            "first",
            "second",
        ),
        "與原候選的結構相似度": (
            "delta",
            "near",
            "far",
            "total",
            "new_ops",
            "new_parts",
            "excess",
            "shared",
            "same_root",
        ),
    }
    contributions = {
        label: sum(weights[k] * (first[k] - second[k]) for k in keys if k in weights)
        for label, keys in labels.items()
    }
    if not sum(contributions.values()):
        return "兩式分數相同，依生成時的順序顯示。"
    return (
        "相較第二式，首選加分最多的項目是「"
        + max(contributions, key=contributions.get)
        + "」。"
    )


def inspect(report, body, *, compose=False):
    options = {}
    if isinstance(body, Evidence):
        task = "fields"
        fields = body.fields
        known = observed(report, body)
    else:
        task = "recovery"
        game, known = free._prepare(report, body.session)
        fields = game.p.fields
        _, local = repair.propose(report, game, known)
        options = {"references": list(game.trees.values()), "incumbents": local}
    metadata = {}
    if compose:
        pool = composition.expand(fields, known, **options)
        selected = composition.ranked(pool, task)
        formulas = [x["formula"] for x in selected]
        origins = [
            next(
                k
                for k in ("local", "scope", "grammar", "clause", "splice")
                if k in x["sources"]
            )
            for x in selected
        ]
        programs = pool.prior.programs + pool.examined
        capped = pool.prior.truncated or pool.capped
        distinct = len(pool.rows)
        metadata["ranking"] = {
            "previous": pool.prior.selected,
            "additional": distinct - pool.previous,
            "reason": _reason(selected, task),
        }
    else:
        result = synthesis.search(fields, known, **options)
        formulas, origins = result.selected, result.origins
        programs, capped, distinct = result.programs, result.truncated, len(result.pool)
    cols = synthesis.columns(fields)
    names = {f.symbol: f.label for f in fields}
    trees = []
    proposals = []
    for f, source in zip(formulas, origins, strict=True):
        tree = live.math.parse(f, cols)
        amounts = [live.math.evaluate(tree, r) for r, _ in known]
        if tree.unit != synthesis.MONEY or amounts != [v for _, v in known]:
            raise EarningsError("試算金額未通過複核。")
        trees.append(tree)
        proposals.append(
            {
                "formula": f,
                "origin": source,
                "explanation": _terms(tree, names) if compose else wording(tree, names),
                "amounts": [live.exact(v) for v in amounts],
            }
        )
    return {
        "state": "review" if proposals else "no_fit",
        **metadata,
        "programs": programs,
        "distinct": distinct,
        "capped": capped,
        "proposals": proposals,
        "example": example(fields, trees),
        "notice": "僅在目前明細上吻合，仍應核對合約原文與適用期間。搜尋有上限，不會寫入原清單。",
    }


def remaining_difference(session, proposals):
    """Illustrate a remaining tie after the last paid turn, without issuing a query."""
    if len(proposals) != 2:
        return None
    proposal = getattr(session.context, "proposal", session.context)
    cols = synthesis.columns(proposal.fields)
    trees = {
        name: live.math.parse(item["formula"], cols)
        for name, item in zip(("first", "second"), proposals, strict=True)
    }
    # Both trees match every observation, so a separating bill cannot be evidence
    # already used. Exclude previously offered historical bills even if unanswered.
    symbols = list(cols)
    used = {
        tuple(sorted(tuple(_number(r[k]) for k in symbols) for r in b.rows))
        for b in getattr(session.context, "batches", ())
    }
    for option in probe.active.probes(proposal, trees, session.settings.max_rows):
        if option.rows not in used:
            return {
                "rows": [
                    dict(zip(symbols, map(str, row), strict=True))
                    for row in option.rows
                ],
                "amounts": list(option.outputs),
            }
    return None
