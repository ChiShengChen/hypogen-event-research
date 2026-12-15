"""Exact symbolic equivalence plus a field-set planner for one accounting identity."""

import ast
import functools
import itertools
import json
import operator
import re
from fractions import Fraction

import sympy as sp

from .design import EQUIV, FIELDS, REPO, tasks

OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}
VARS = {name: sp.Symbol(name) for name in FIELDS}
VARS["o"] = VARS["r"] - VARS["c"]


@functools.lru_cache(maxsize=2048)
def parse(text):
    if len(text) > 192 or not re.fullmatch(r"[rcopfms() +*/\t-]+", text):
        raise ValueError("alphabet")
    try:
        root = ast.parse(text.strip(), mode="eval")
    except SyntaxError as exc:
        raise ValueError("syntax") from exc
    if len(list(ast.walk(root))) > 48:
        raise ValueError("complexity")
    names = set()

    def check(n):
        if isinstance(n, ast.Name) and n.id in FIELDS:
            names.add(n.id)
        elif isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
            check(n.operand)
        elif isinstance(n, ast.BinOp) and type(n.op) in OPS:
            check(n.left)
            check(n.right)
        else:
            raise ValueError("grammar")

    check(root.body)
    return root.body, frozenset(names)


def value(text, data):
    # Never compile a generated expression. Traverse only the checked nodes.
    def walk(n):
        if isinstance(n, ast.Name):
            return data[n.id]
        if isinstance(n, ast.UnaryOp):
            return OPS[type(n.op)](walk(n.operand))
        a, b = walk(n.left), walk(n.right)
        if isinstance(n.op, ast.Div) and b == 0:
            raise ZeroDivisionError
        return OPS[type(n.op)](a, b)

    return walk(parse(text)[0])


def charge(text, fees):
    return sum(fees[f] for f in parse(text)[1])


@functools.lru_cache(maxsize=2048)
def diagnose(text, target):
    try:
        parse(text)
        data = disclosures()
        for record in data:
            if value(text, record["values"]) != value(target, record["values"]):
                return "wrong_value"
        if sp.cancel(value(text, VARS) - value(target, VARS)) != 0:
            return "not_identity"
    except ZeroDivisionError:
        return "undefined"
    except ValueError as error:
        return str(error)
    return "ok"


def fractions(record):
    return {
        k: Fraction(str(record[name])) for k, name in FIELDS.items() if name in record
    }


@functools.lru_cache
def disclosures():
    out = []
    for year in (2024, 2025):
        path = REPO / f"benchmarks/airline_outcomes_{year}.json"
        for row in json.loads(path.read_text(), parse_float=Fraction):
            fields = fractions(row["actual"])
            assert fields["r"] - fields["c"] == fields["o"]
            assert len(fields) == 7 and row["year"] == year
            out.append(
                dict(
                    year=year,
                    ticker=row["issuer"],
                    url=row["source"]["url"],
                    values=fields,
                )
            )
    assert len(out) == len({(r["year"], r["ticker"]) for r in out}) == 16
    return out


def routes(t):
    return t["target"], t["target"].replace(t["field"], EQUIV[t["field"]])


def joint_plan(proposals, fees):
    """Minimum-cost field union over given equivalent routes, paying for each field once."""
    universe = list(fees)
    if not proposals or not all(proposals) or any(v < 0 for v in fees.values()):
        raise ValueError("empty choices or negative fee")
    for options in proposals:
        for opt in options:
            if diagnose(opt, options[0]) != "ok":
                raise ValueError("different measurements")
    choices = []
    for n in range(len(universe) + 1):
        for subset in itertools.combinations(universe, n):
            fields = set(subset)
            plan = []
            for options in proposals:
                feasible = [s for s in options if parse(s)[1] <= fields]
                if not feasible:
                    break
                plan.append(min(feasible, key=lambda s: (charge(s, fees), len(s), s)))
            if len(plan) == len(proposals):
                choices.append((sum(fees[k] for k in subset), n, subset, plan))
    if not choices:
        raise ValueError("insufficient accessible fields")
    cost, _, needed, formulas = min(choices)
    return dict(cost=cost, fields="".join(needed), formulas=formulas)


def archive_control():
    forecasts = {}
    for year in (2024, 2025):
        path = REPO / f"docs/experiments/price-volume-profit/{year}/predictions.json"
        forecasts[year] = json.loads(path.read_text(), parse_float=Fraction)
    items = [t for t in tasks() if not t["expanded"]]
    unit = dict.fromkeys(FIELDS, 1)
    out = []
    for label, requested in [
        ("all", items),
        ("paired", [t for t in items if "f" not in t["target"]]),
    ]:
        options = [routes(t) for t in requested]
        plan = joint_plan(options, unit)
        plan["separate"] = sum(charge(opts[0], unit) for opts in options)
        plan["direct_union"] = len(
            set.union(*(set(parse(opts[0])[1]) for opts in options))
        )
        plan["n"] = len(options)
        out.append((label, plan))
    rows = []
    for d in disclosures():
        pred = forecasts[d["year"]][d["ticker"]]["economic"]
        both = [fractions(pred[key]["implied"]) for key in ("first", "rival")]
        for point in both:
            assert abs(point["o"] - (point["r"] - point["c"])) < Fraction(1, 10**7)
            point["o"] = point["r"] - point["c"]
        for t in items:
            direct, expanded = routes(t)
            a = value(direct, d["values"])
            b = value(expanded, d["values"])
            assert a == b
            row = dict(
                year=d["year"],
                issuer=d["ticker"],
                measure=t["measure"],
                compact=direct,
                expanded=expanded,
                actual=float(a),
                source=d["url"],
            )
            if "f" in direct:
                row.update(
                    first=None, rival=None, compact_vote=None, expanded_vote=None
                )
            else:
                votes = []
                for route, observed in [(direct, a), (expanded, b)]:
                    x, y = [value(route, point) for point in both]
                    votes.append(
                        "tie"
                        if x == y or abs(observed - x) == abs(observed - y)
                        else (
                            "first"
                            if abs(observed - x) < abs(observed - y)
                            else "rival"
                        )
                    )
                assert votes[0] == votes[1]
                row.update(
                    first=float(x),
                    rival=float(y),
                    compact_vote=votes[0],
                    expanded_vote=votes[1],
                )
            rows.append(row)
    counts = {
        vote: sum(r["compact_vote"] == vote for r in rows)
        for vote in ("first", "rival", "tie")
    }
    return dict(plans=dict(out), checked=len(rows), votes=counts), rows
