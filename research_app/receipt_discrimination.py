"""Two-step information acquisition for the contract rules still in play.

A reply concerns a hypothetical contract example. It is never a payment, never
a model call and never silently appended to the historical receipt transcript.
"""

from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from math import log2
from typing import Annotated

from pydantic import Field

from . import contrast
from . import receipt_alternatives as extra
from . import receipt_clarification as single
from . import receipt_inquiry as live
from .earnings import EarningsError
from .enrichment import digest
from .schema import Schema
from .settlement_math import _number

Weight = Annotated[int, Field(strict=True, ge=1, le=10000)]


class Settings(Schema):
    budget: int = Field(default=3, strict=True, ge=1, le=6)
    attempts: int = Field(default=2, strict=True, ge=1, le=2)
    max_rows: int = Field(default=3, strict=True, ge=1, le=3)
    answer_pct: int = Field(default=100, strict=True, ge=0, le=100)
    price_millibits: int = Field(default=50, strict=True, ge=0, le=3000)
    weights: list[Weight] | None = Field(default=None, min_length=2, max_length=6)


class Session(Schema):
    context: extra.Candidates | extra.Inquiry
    settings: Settings = Field(default_factory=Settings)
    replies: list[live.Reading] = Field(default_factory=list, max_length=2)


@dataclass(frozen=True)
class Probe:
    rows: tuple
    outputs: tuple[str, ...]


@dataclass(frozen=True)
class Choice:
    probe: Probe
    immediate: float
    bits: float
    effort: float
    net: float
    branches: tuple


def probes(p, trees, max_rows):
    """Use the previous question generator's finite grid, restricted to positive inputs."""
    names = [f.symbol for f in p.fields]
    grid = {
        tuple(sorted(rows))
        for rows in single.examples(len(names))
        if len(rows) <= max_rows and all(all(r) for r in rows)
    }
    for rows in sorted(grid, key=lambda v: (len(v), sum(map(sum, v)), v)):
        values = [dict(zip(names, map(Fraction, r), strict=True)) for r in rows]
        try:
            outputs = tuple(
                live.exact(live.math.evaluate(tree, values)) for tree in trees.values()
            )
        except EarningsError:
            continue
        if len(set(outputs)) > 1:
            yield Probe(rows, outputs)


def entropy(weights):
    total = sum(weights)
    return sum(w / total * log2(total / w) for w in weights)


def policy(bank, weights, settings):
    """Optimize expected entropy reduction less a charge per row, including stopping.

    Within an active set, probes with the same partition and length have the
    same successful continuations. Keep the cheapest-to-read representative
    and one alternate for a possible nonresponse. Never repeat an input.
    """
    a = settings.answer_pct / 100
    price = settings.price_millibits / 1000

    @cache
    def profiles(active):
        groups = defaultdict(list)
        for probe in bank:
            buckets = defaultdict(list)
            for i in active:
                buckets[probe.outputs[i]].append(i)
            if len(buckets) > 1:
                partition = tuple(sorted(map(tuple, buckets.values())))
                options = groups[(len(probe.rows), partition)]
                if len(options) < 2:
                    options.append(probe)
        total = sum(weights[i] for i in active)
        out = []
        for (cost, parts), options in groups.items():
            mass = [sum(weights[i] for i in group) for group in parts]
            out.append(
                (
                    cost,
                    options,
                    entropy(mass),
                    tuple((g, m / total) for g, m in zip(parts, mass, strict=True)),
                )
            )
        return out

    @cache
    def rank(active, budget, left, blocked=None):
        if left <= 0 or budget <= 0 or len(active) < 2:
            return ()
        choices = []
        for cost, options, info, branches in profiles(active):
            if cost > budget:
                continue
            probe = next((x for x in options if x != blocked), None)
            if probe is None:
                continue
            bits = a * info
            effort = float(cost)
            if left > 1 and cost < budget:
                # A successful probe is constant in any of its answer branches.
                # It can only recur after a missing reply, so block it there.
                continuations = [(g, a * prob, None) for g, prob in branches]
                continuations.append((active, 1 - a, probe))
                for group, prob, skip in continuations:
                    if not prob or len(group) < 2:
                        continue
                    later = rank(group, budget - cost, left - 1, skip)
                    if later and later[0].net > 1e-12:
                        bits += prob * later[0].bits
                        effort += prob * later[0].effort
            choices.append(
                Choice(probe, a * info, bits, effort, bits - price * effort, branches)
            )

        def order(x):
            rows = x.probe.rows
            return (
                -round(x.net, 12),
                round(x.effort, 12),
                -round(x.immediate, 12),
                len(rows),
                sum(map(sum, rows)),
                rows,
            )

        return tuple(sorted(choices, key=order))

    return rank


def describe(p, choice, active, ids):
    rows = [
        {f.symbol: str(v) for f, v in zip(p.fields, r, strict=True)}
        for r in choice.probe.rows
    ]
    lines = [
        "、".join(f"{f.label} {r[f.symbol]} {f.unit}" for f in p.fields) for r in rows
    ]
    detail = " / ".join(f"第{i}列為{line}" for i, line in enumerate(lines, 1))
    question = (
        f"若合約允許且本期只有下列明細（{detail}），「{p.target}」依約應結清多少元？"
        "請列明適用條款與計算過程。若此情形不成立，請說明限制。"
    )
    predictions = {ids[i]: choice.probe.outputs[i] for i in active}
    branches = [
        {
            "amount": choice.probe.outputs[g[0]],
            "keep": [ids[i] for i in g],
            "probability": round(prob, 9),
        }
        for g, prob in choice.branches
    ]
    return {
        "question": question,
        "rows": rows,
        "predictions": predictions,
        "branches": branches,
        "cost": len(rows),
        "immediate_bits": round(choice.immediate, 9),
        "expected_bits": round(choice.bits, 9),
        "expected_cost": round(choice.effort, 9),
        "net_bits": round(choice.net, 9),
    }


def plan(report, body):
    cfg = body.settings
    ctx = body.context
    if isinstance(ctx, extra.Inquiry):
        p = ctx.proposal
        eligible = live.plan(report, ctx)["active"]
    else:
        p = ctx
        eligible = None
    trees = live.compile_rules(contrast.event_body(report), p)
    all_ids = tuple(trees)
    weights = cfg.weights or [1] * len(trees)
    if len(weights) != len(trees):
        raise EarningsError("請依原提案順序為每個候選填一個正整數權重。")
    ids = all_ids if eligible is None else tuple(eligible)
    weights = tuple(weights[all_ids.index(k)] for k in ids)
    active = tuple(range(len(ids)))
    if len(body.replies) > cfg.attempts:
        raise EarningsError("超過條款追問次數。")
    choices = (
        tuple(probes(p, {k: trees[k] for k in ids}, cfg.max_rows))
        if len(ids) > 1
        else ()
    )
    rank = policy(choices, weights, cfg)
    identity = digest(
        [
            "active-clauses-v1",
            contrast.event_card(report),
            body.model_dump(exclude={"replies"}),
        ]
    )
    trace = []
    budget = cfg.budget
    blocked = None
    for step in range(len(body.replies) + 1):
        options = rank(active, budget, cfg.attempts - step, blocked)
        pick = options[0] if options and options[0].net > 1e-12 else None
        key = digest([identity, trace, pick.probe.rows if pick else None])
        if step == len(body.replies):
            break
        reply = body.replies[step]
        if pick is None or reply.key != key:
            raise EarningsError("回覆與目前問題、設定或紀錄不符，請重新開始。")
        card = describe(p, pick, active, ids)
        budget -= len(pick.probe.rows)
        blocked = pick.probe
        amount = None
        if reply.amount is not None:
            amount = live.exact(_number(reply.amount))
            active = tuple(i for i in active if pick.probe.outputs[i] == amount)
        trace.append(
            {
                "source": reply.source,
                "amount": amount,
                "cost": card["cost"],
                "question": card["question"],
                "remaining": [ids[i] for i in active],
            }
        )
    if not active:
        status = "conflict"
    elif len(active) == 1:
        status = "singleton"
    elif pick:
        status = "ask"
    elif not budget or len(trace) == cfg.attempts:
        status = "budget"
    elif options:
        status = "low_value"
    elif rank(active, cfg.max_rows, 1, blocked):
        status = "budget"
    else:
        status = "indistinguishable"
    mass = sum(weights[i] for i in active)
    alternatives = {}
    for option in options:
        n = len(option.probe.rows)
        if n not in alternatives:
            alternatives[n] = describe(p, option, active, ids)
    return {
        "status": status,
        "initial": list(ids),
        "active": [ids[i] for i in active],
        "probabilities": {ids[i]: round(weights[i] / mass, 9) for i in active},
        "entropy_bits": round(entropy([weights[i] for i in active]), 9)
        if active
        else None,
        "spent": cfg.budget - budget,
        "remaining": budget,
        "attempts_left": cfg.attempts - len(trace),
        "trace": trace,
        "next": ({**describe(p, pick, active, ids), "key": key} if pick else None),
        "best_by_cost": list(alternatives.values()),
    }
