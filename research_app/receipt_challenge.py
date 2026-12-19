"""Optional falsification after narrowing the original list to a singleton.

Never rank the alternatives as true. A challenge uses only unspent allowance
and cannot overwrite answers or rescue the original closed-list score.
"""

from fractions import Fraction

from . import contrast
from . import receipt_alternatives as extra
from . import receipt_discovery as search
from . import receipt_discrimination as active
from . import receipt_inquiry as live
from .earnings import EarningsError
from .enrichment import digest
from .settlement_math import _number


class Request(active.Session):
    challenge: live.Reading | None = None


def _observations(report, session):
    """Rebuild rows from issued questions, never from a client-supplied trace."""
    ctx = session.context
    if isinstance(ctx, extra.Inquiry):
        batches = {b.id: b.rows for b in ctx.batches}
        for entry in live.plan(report, ctx)["trace"]:
            yield batches[entry["ticket"]], entry["amount"]
    for i, reply in enumerate(session.replies):
        prefix = session.model_copy(update={"replies": session.replies[:i]})
        yield active.plan(report, prefix)["next"]["rows"], reply.amount


def _values(rows):
    return [{k: _number(v) for k, v in row.items()} for row in rows]


def _shape(values):
    return tuple(sorted(tuple(sorted(row.items())) for row in values))


def check(report, session, result):
    if result["status"] != "singleton":
        return None
    ctx = session.context
    p = ctx.proposal if isinstance(ctx, extra.Inquiry) else ctx
    event = contrast.event_body(report)
    pick = result["active"][0]
    trees = {pick: live.compile_rules(event, p)[pick]}
    columns = {
        f.symbol: live.math.Input(**f.model_dump(), quote=f.label, kind="row")
        for f in p.fields
    }
    known = []
    asked = set()
    for rows, amount in _observations(report, session):
        values = _values(rows)
        asked.add(_shape(values))
        if amount is not None:
            known.append((values, _number(amount)))
    matches = {}
    for item in search.audit(report, p)["suggestions"]:
        rule = item["rule"]
        tree = live.math.parse(rule["formula"], columns)
        if all(live.math.evaluate(tree, rows) == value for rows, value in known):
            name = f"X{len(matches) + 1}"
            trees[name] = tree
            matches[name] = {
                "formula": rule["formula"],
                "origin": item["origin"],
                "change": item["change"],
            }
    audit = {
        "pick": pick,
        "matches": matches,
        "observations": len(known),
        "next": None,
        "reply": None,
    }
    limit = min(session.settings.max_rows, result["remaining"])
    if (
        not matches
        or not limit
        or not result["attempts_left"]
        or not session.settings.answer_pct
    ):
        return audit

    def preference(t):
        # Break as many ties with the incumbent as possible, then prefer shorter questions.
        return (
            t.outputs.count(t.outputs[0]),
            len(t.rows),
            sum(map(sum, t.rows)),
            t.rows,
        )

    def fresh(t):
        rows = [
            {f.symbol: Fraction(x) for f, x in zip(p.fields, row, strict=True)}
            for row in t.rows
        ]
        return _shape(rows) not in asked

    best = min(
        (t for t in active.probes(p, trees, limit) if fresh(t)),
        key=preference,
        default=None,
    )
    if best:
        card = active.describe(
            p, active.Choice(best, 0, 0, 0, 0, ()), range(len(trees)), tuple(trees)
        )
        query = {k: card[k] for k in ("question", "rows", "predictions", "cost")}
        query["key"] = digest(
            [
                "clause-challenge-v1",
                contrast.event_card(report),
                session.model_dump(),
                matches,
                query,
            ]
        )
        audit["next"] = query
    return audit


def inspect(report, body):
    session = active.Session(
        context=body.context, settings=body.settings, replies=body.replies
    )
    result = active.plan(report, session)
    audit = check(report, session, result)
    result["challenge"] = audit
    reply = body.challenge
    if reply is None:
        return result
    q = audit and audit["next"]
    if not q or q["key"] != reply.key:
        raise EarningsError("反例回覆與本次問題或剩餘額度不符。")
    amount = live.exact(_number(reply.amount)) if reply.amount is not None else None
    status = (
        "missing"
        if amount is None
        else "consistent"
        if q["predictions"][audit["pick"]] == amount
        else "contradiction"
    )
    audit["reply"] = {
        "question": q["question"],
        "amount": amount,
        "source": reply.source,
        "cost": q["cost"],
        "status": status,
        "fits": [k for k, v in q["predictions"].items() if amount == v],
    }
    audit["next"] = None
    result["remaining"] -= q["cost"]
    result["spent"] += q["cost"]
    result["attempts_left"] -= 1
    if status == "contradiction":
        result.update(status="conflict", active=[], probabilities={}, entropy_bits=None)
    return result
