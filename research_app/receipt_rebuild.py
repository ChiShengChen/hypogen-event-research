"""Recover provisional settlement hypotheses only after a replayed contradiction."""

from dataclasses import replace
from fractions import Fraction
from itertools import chain, zip_longest

from . import contrast
from . import receipt_challenge as old
from . import receipt_discovery as edits
from . import receipt_discrimination as active
from . import receipt_inquiry as live
from . import receipt_stress as stress
from .earnings import EarningsError
from .enrichment import digest
from .settlement_math import _number

LIMIT = 192
NOTICE = (
    "相符只代表能重算目前的金額。請查原文與適用範圍，試案不會取代原候選或自動登記。"
)


class Request(old.Request):
    followup: live.Reading | None = None


def _inputs(tree):
    return frozenset(x.op for x in tree.walk() if not x.args)


def _edits(t, parts):
    op = t.op
    if not t.args:
        return
    if op in ("SUM", "PEAK"):
        other = "PEAK" if op == "SUM" else "SUM"
        yield "合計與單筆最高互換", replace(t, op=other).render()
        x = t.args[0]
        if x.op in ("+", "-", "MIN", "MAX"):
            a, b = x.args
            for l, r in (("SUM", "SUM"), ("SUM", "PEAK"), ("PEAK", "SUM")):
                yield (
                    "拆開費目後分別彙總",
                    edits._join(x.op, [f"{l}({a.render()})", f"{r}({b.render()})"]),
                )
    if op in ("MIN", "MAX", "+", "-"):
        a, b = t.args
        if a.op in ("SUM", "PEAK") and b.op in ("SUM", "PEAK"):
            inner = edits._join(op, [a.args[0].render(), b.args[0].render()])
            for agg in ("SUM", "PEAK"):
                yield "先逐列結算再彙總", f"{agg}({inner})"
        if op in ("MIN", "MAX"):
            for part in t.args:
                yield "取消擇價或上限", part.render()
        if op == "+":
            yield "同時給付改成擇高", edits._join("MAX", [x.render() for x in t.args])
        if op == "MAX":
            yield "擇高改成同時給付", edits._join("+", [x.render() for x in t.args])
    if op == "POS" and t.args[0].op == "-":
        a, b = t.args[0].args
        if b.op == "+":
            yield (
                "扣抵合計改為擇高",
                f"POS({a.render()}-MAX({b.args[0].render()},{b.args[1].render()}))",
            )
    if op in ("GT", "GE"):
        yield "改變等號的歸屬", replace(t, op="GE" if op == "GT" else "GT").render()
    for other in parts:
        if (
            t != other
            and t.level == other.level
            and t.unit == other.unit
            and _inputs(t) == _inputs(other)
        ):
            yield "改用其他候選的同欄位算法", other.render()
    for i, child in enumerate(t.args):
        for label, formula in _edits(child, parts):
            values = [a.render() for a in t.args]
            values[i] = formula
            yield label, edits._join(op, values)


def _pool(trees, columns):
    sources = sorted(trees, key=lambda k: trees[k].render())
    parts = sorted(
        {x for t in trees.values() for x in t.walk() if x.args},
        key=lambda t: t.render(),
    )
    seen = set(trees.values())

    def stream(tree):
        return chain(
            ((x.action, x.formula) for x in edits.changes(tree)), _edits(tree, parts)
        )

    for group in zip_longest(*(stream(trees[k]) for k in sources)):
        for k, change in zip(sources, group, strict=True):
            if not change:
                continue
            label, formula = change
            if len(formula) > 128:
                continue
            try:
                tree = live.math.parse(formula, columns)
            except EarningsError:
                continue
            if tree in seen or tree.unit != live.math.dimension("元"):
                continue
            seen.add(tree)
            yield k, label, formula, tree
            if len(seen) - len(trees) >= LIMIT:
                return


def _historical(report, session, game):
    """Use issued questions and exact replies. No client-provided row trace."""
    known = list(game.known)
    used = set(game.used)
    for i, reply in enumerate(session.replies):
        prior = session.model_copy(
            update={"replies": session.replies[:i], "challenge": None}
        )
        rows = stress._replay(report, prior, game)["next"]["rows"]
        values = old._values(rows)
        used.add(tuple(sorted(tuple(r[k] for k in game.symbols) for r in values)))
        if reply.amount is not None:
            known.append((values, _number(reply.amount)))
    if session.challenge:
        prior = session.model_copy(update={"challenge": None})
        rows = stress._replay(report, prior, game)["challenge"]["next"]["rows"]
        values = old._values(rows)
        used.add(tuple(sorted(tuple(r[k] for k in game.symbols) for r in values)))
        if session.challenge.amount is not None:
            known.append((values, _number(session.challenge.amount)))
    return known, used


def propose(report, game, known):
    p = game.p
    trees = live.compile_rules(contrast.event_body(report), p)
    columns = {
        f.symbol: live.math.Input(**f.model_dump(), quote=f.label, kind="row")
        for f in p.fields
    }
    batches = [game.values(rows) for rows in edits._probes(game.symbols)]
    groups = {}
    examined = 0
    for src, label, formula, tree in _pool(trees, columns):
        examined += 1
        if any(live.math.evaluate(tree, rows) != amount for rows, amount in known):
            continue
        try:
            signature = tuple(live.exact(live.math.evaluate(tree, b)) for b in batches)
        except EarningsError:
            continue
        item = {"origin": src, "change": label, "formula": formula}
        # Prefer a formulation retaining the announcement's vocabulary, then simplicity.
        score = (
            len(columns) - len(_inputs(tree)),
            abs(len(list(tree.walk())) - len(list(trees[src].walk()))),
            len(formula),
            formula,
        )
        groups.setdefault(signature, []).append((score, item, tree))
    candidates = []
    for sig, group in groups.items():
        score, item, tree = min(group, key=lambda v: v[0])
        votes = len({a["origin"] for _, a, _ in group})
        candidates.append((score[:1] + (-votes,) + score[1:], item, tree, sig))
    candidates.sort(key=lambda row: row[0])
    return examined, candidates


def _next(game, selected, limit, used):
    if len(selected) < 2 or limit <= 0:
        return None
    trees = {k: v[2] for k, v in selected.items()}

    def key(probe):
        return (
            len(probe.rows),
            -abs(Fraction(probe.outputs[0]) - Fraction(probe.outputs[1])),
            sum(map(sum, probe.rows)),
            probe.rows,
        )

    probe = min(
        (b for b in active.probes(game.p, trees, limit) if b.rows not in used),
        key=key,
        default=None,
    )
    if not probe:
        return None
    q = active.describe(
        game.p, active.Choice(probe, 0, 0, 0, 0, ()), range(len(trees)), tuple(trees)
    )
    return {k: q[k] for k in ("question", "predictions", "cost", "rows")}


def inspect(report, body):
    session = old.Request(
        context=body.context,
        settings=body.settings,
        replies=body.replies,
        challenge=body.challenge,
    )
    game = stress.Planner(report, session)
    base = stress._replay(report, session, game)
    result = {
        "original_status": base["status"],
        "state": "not_triggered",
        "examined": 0,
        "distinct": 0,
        "suggestions": {},
        "next": None,
        "reply": None,
        "notice": NOTICE,
        **{k: base[k] for k in ("spent", "remaining", "attempts_left")},
    }
    if base["status"] != "conflict":
        if body.followup:
            raise EarningsError("原候選仍可能相符，無法提交重建回覆。")
        return result
    known, used = _historical(report, session, game)
    if not known:
        raise EarningsError("請先取得可核對的金額。")
    examined, all_choices = propose(report, game, known)
    selected = {f"R{i}": x for i, x in enumerate(all_choices[:2], 1)}
    result.update(
        examined=examined,
        distinct=len(all_choices),
        observed=[live.exact(v) for _, v in known],
        suggestions={k: v[1] for k, v in selected.items()},
        state="review" if selected else "no_fit",
    )
    query = None
    if base["attempts_left"] and game.cfg.answer_pct:
        query = _next(game, selected, min(base["remaining"], game.cfg.max_rows), used)
    if query:
        query["key"] = digest(
            [
                "rebuild-v1",
                contrast.event_card(report),
                session.model_dump(),
                result["suggestions"],
                query,
            ]
        )
        result["next"] = query
    reply = body.followup
    if reply:
        if not query or query["key"] != reply.key:
            raise EarningsError("重建問題、回覆或預算已變更，請重新核對。")
        amount = live.exact(_number(reply.amount)) if reply.amount is not None else None
        fits = [
            k for k, v in query["predictions"].items() if amount is None or amount == v
        ]
        result.update(
            next=None,
            reply={
                "question": query["question"],
                "amount": amount,
                "source": reply.source,
                "fits": fits,
                "cost": query["cost"],
            },
            state="review" if fits else "rejected",
        )
        result["spent"] += query["cost"]
        result["remaining"] -= query["cost"]
        result["attempts_left"] -= 1
    return result
