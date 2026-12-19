"""Test a shortlist against omitted rules without promoting any invented rule.

The normal question is replaced only within its exact (row count, partition)
class. A separate, optional check can spend a remaining turn on a singleton.
All calculations are local. The original planner and signed replays stay intact.
"""

from collections import defaultdict
from dataclasses import replace
from fractions import Fraction
from itertools import combinations

from . import contrast
from . import receipt_alternatives as extra
from . import receipt_challenge as guard
from . import receipt_discovery as search
from . import receipt_discrimination as active
from . import receipt_inquiry as live
from .earnings import EarningsError
from .enrichment import digest
from .settlement_math import _number


def partition(probe, keep):
    """Same groups of *identities*, independent of the predicted amount labels."""
    groups = defaultdict(list)
    for i in keep:
        groups[probe.outputs[i]].append(i)
    return tuple(tuple(group) for group in groups.values())


def variety(rows, units):
    columns = list(zip(*rows, strict=True))
    reversals = 0
    for i, j in combinations(range(len(units)), 2):
        if units[i] == units[j]:
            signs = {r[i] > r[j] for r in rows if r[i] != r[j]}
            reversals += len(signs) == 2
    return (
        sum(len(set(c)) > 1 for c in columns),
        reversals,
        len({value for row in rows for value in row}),
        sum(len(set(row)) for row in rows),
    )


class Planner:
    def __init__(self, report, body):
        self.cfg = cfg = body.settings
        ctx = body.context
        history = isinstance(ctx, extra.Inquiry)
        self.p = p = ctx.proposal if history else ctx
        self.symbols = [f.symbol for f in p.fields]
        self.units = [live.math.dimension(f.unit) for f in p.fields]
        trees = live.compile_rules(contrast.event_body(report), p)
        ids = tuple(trees)
        weights = cfg.weights or [1] * len(trees)
        if len(weights) != len(trees):
            raise EarningsError("請依原提案順序為每個候選填一個正整數權重。")
        self.ids = ids
        self.used = set()
        self.known = []
        if history:
            prior = live.plan(report, ctx)
            self.ids = tuple(prior["active"])
            by_id = {b.id: b.rows for b in ctx.batches}
            for entry in prior["trace"]:
                values = guard._values(by_id[entry["ticket"]])
                self.used.add(
                    tuple(sorted(tuple(r[k] for k in self.symbols) for r in values))
                )
                if entry["amount"] is not None:
                    self.known.append((values, _number(entry["amount"])))
        self.weights = tuple(weights[ids.index(k)] for k in self.ids)
        self.initial = tuple(range(len(self.ids)))
        self.trees = {k: trees[k] for k in self.ids}
        cols = {
            f.symbol: live.math.Input(**f.model_dump(), quote=f.label, kind="row")
            for f in p.fields
        }
        self.outside = {}
        for i, item in enumerate(search.audit(report, p)["suggestions"], 1):
            rule = item["rule"]
            tree = live.math.parse(rule["formula"], cols)
            self.outside[f"X{i}"] = (
                tree,
                {
                    "formula": rule["formula"],
                    "origin": item["origin"],
                    "change": item["change"],
                },
            )
        self.bank = tuple(
            b
            for b in active.probes(p, self.trees, cfg.max_rows)
            if b.rows not in self.used
        )
        self.rank = active.policy(self.bank, self.weights, cfg)
        self.predicted = {}

    def values(self, rows):
        return [dict(zip(self.symbols, map(Fraction, r), strict=True)) for r in rows]

    def matches(self, known):
        return {
            k: info
            for k, (tree, info) in self.outside.items()
            if all(live.math.evaluate(tree, rows) == amount for rows, amount in known)
        }

    def outside_values(self, rows):
        if rows not in self.predicted:
            values = self.values(rows)
            outputs = {}
            for k, (tree, _) in self.outside.items():
                try:
                    outputs[k] = live.exact(live.math.evaluate(tree, values))
                except EarningsError:
                    # An inadmissible counterfactual is never evidence of a split.
                    continue
            self.predicted[rows] = outputs
        return self.predicted[rows]

    def merit(self, rows, amounts, matches):
        predictions = self.outside_values(rows)
        separated = sum(
            k in predictions and predictions[k] not in amounts for k in matches
        )
        return (separated, *variety(rows, self.units))

    def peers(self, anchor, keep, blocked):
        groups = partition(anchor, keep)
        return [
            b
            for b in self.bank
            if b != blocked
            and len(b.rows) == len(anchor.rows)
            and partition(b, keep) == groups
        ]

    def rerank(self, choice, keep, blocked, matches):
        peers = self.peers(choice.probe, keep, blocked)

        def score(probe):
            return self.merit(probe.rows, {probe.outputs[i] for i in keep}, matches)

        # Stable order is the original grid order. No optimization over labels.
        best = max(peers, key=score)
        return replace(choice, probe=best), {
            "equivalent_questions": len(peers),
            "separates": score(best)[0],
            "alternatives": len(matches),
            "changed": best != choice.probe,
        }

    def checks(self, index, used, limit):
        """Single-candidate controls can be informative even without an explicit rival."""
        tree = self.trees[self.ids[index]]
        grid = {
            tuple(sorted(rows))
            for rows in active.single.examples(len(self.symbols))
            if len(rows) <= limit and all(all(r) for r in rows)
        }
        for rows in sorted(grid - used, key=lambda r: (len(r), sum(map(sum, r)), r)):
            try:
                amount = live.exact(live.math.evaluate(tree, self.values(rows)))
            except EarningsError:
                continue
            yield rows, amount

    def verify(self, index, used, limit, matches):
        def priority(pair):
            rows, amount = pair
            return self.merit(rows, {amount}, matches)

        return max(self.checks(index, used, limit), key=priority, default=None)


def inspect(report, body):
    """Stateless. Rebuild all questions from the bound context and prior replies."""
    return _replay(report, body, Planner(report, body))


def _replay(report, body, game):
    cfg = game.cfg
    identity = digest(
        [
            "stress-v1",
            contrast.event_card(report),
            body.context.model_dump(),
            cfg.model_dump(),
        ]
    )
    keep = game.initial
    budget = cfg.budget
    known = list(game.known)
    used = set(game.used)
    trace = []
    blocked = None
    for step in range(len(body.replies) + 1):
        left = cfg.attempts - step
        options = game.rank(keep, budget, left, blocked)
        matches = game.matches(known)
        q = None
        if options and options[0].net > 1e-12:
            choice, detail = game.rerank(options[0], keep, blocked, matches)
            q = active.describe(game.p, choice, keep, game.ids)
            q["design"] = detail
            q["key"] = digest([identity, trace, "compare", q])
        if step == len(body.replies):
            break
        reply = body.replies[step]
        if not q or reply.key != q["key"]:
            raise EarningsError("回覆與漏項檢查的問題、設定或紀錄不符。")
        blocked = choice.probe
        used.add(blocked.rows)
        amount = live.exact(_number(reply.amount)) if reply.amount is not None else None
        if amount is not None:
            known.append((game.values(blocked.rows), _number(amount)))
            keep = tuple(i for i in keep if blocked.outputs[i] == amount)
        budget -= q["cost"]
        trace.append(
            {
                "question": q["question"],
                "key": q["key"],
                "amount": amount,
                "source": reply.source,
                "cost": q["cost"],
                "remaining": [game.ids[i] for i in keep],
            }
        )
    audit = None
    if len(keep) == 1:
        pick = game.ids[keep[0]]
        audit = {
            "pick": pick,
            "matches": matches,
            "observations": len(known),
            "next": None,
            "reply": None,
        }
        if budget and left and cfg.answer_pct:
            pair = game.verify(keep[0], used, min(budget, cfg.max_rows), matches)
            if pair:
                rows, amount = pair
                predictions = {pick: amount}
                predictions.update(
                    {k: v for k, v in game.outside_values(rows).items() if k in matches}
                )
                card = active.describe(
                    game.p,
                    active.Choice(active.Probe(rows, (amount,)), 0, 0, 0, 0, ()),
                    (0,),
                    (pick,),
                )
                check = {k: card[k] for k in ("question", "rows", "cost")}
                check["predictions"] = predictions
                check["key"] = digest([identity, trace, "verify", matches, check])
                audit["next"] = check
    reply = body.challenge
    if reply is not None:
        check = audit and audit["next"]
        if not check or check["key"] != reply.key:
            raise EarningsError("覆核回覆與漏項檢查或剩餘額度不符。")
        amount = live.exact(_number(reply.amount)) if reply.amount is not None else None
        if amount is None:
            verdict = "missing"
        else:
            known.append((guard._values(check["rows"]), _number(amount)))
            matches = game.matches(known)
            verdict = (
                "consistent"
                if check["predictions"][audit["pick"]] == amount
                else "contradiction"
            )
            if verdict == "contradiction":
                keep = ()
        audit["reply"] = {
            "question": check["question"],
            "source": reply.source,
            "amount": amount,
            "cost": check["cost"],
            "status": verdict,
            "fits": [k for k, v in check["predictions"].items() if v == amount],
        }
        audit["next"] = None
        budget -= check["cost"]
        left -= 1
    if not keep:
        status = "conflict"
    elif len(keep) == 1:
        status = "singleton"
    elif q:
        status = "ask"
    elif not budget or not left:
        status = "budget"
    elif options:
        status = "low_value"
    elif game.rank(keep, cfg.max_rows, 1, blocked):
        status = "budget"
    else:
        status = "indistinguishable"
    mass = sum(game.weights[i] for i in keep)
    return {
        "status": status,
        "active": [game.ids[i] for i in keep],
        "conditional_weights": {
            game.ids[i]: round(game.weights[i] / mass, 9) for i in keep
        }
        if len(keep) > 1
        else {},
        "entropy_bits": round(active.entropy([game.weights[i] for i in keep]), 9)
        if keep
        else None,
        "spent": cfg.budget - budget,
        "remaining": budget,
        "attempts_left": left,
        "trace": trace,
        "next": q,
        "challenge": audit,
        "compatible_alternatives": matches,
        "notice": "清單內唯一相符仍待核對。清單外試案只用於反證，不會自動遞補。",
    }
