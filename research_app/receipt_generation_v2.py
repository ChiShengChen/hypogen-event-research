"""Check newly generated receipt rules without changing sealed inquiry replay."""
from . import contrast, receipt_inquiry
from .earnings import EarningsError


def _add_terms(terms):
    """Canonicalize exact signed sums without expanding nonlinear expressions."""
    coefficients = {}
    for key, coefficient in terms:
        if key[0] == "ADD":
            for part, inner in key[1]:
                coefficients[part] = coefficients.get(part, 0) + coefficient * inner
        elif key[0] != "ZERO":
            coefficients[key] = coefficients.get(key, 0) + coefficient
    items = tuple(sorted((key, count) for key, count in coefficients.items() if count))
    if not items:
        return ("ZERO",)
    if len(items) == 1 and items[0][1] == 1:
        return items[0][0]
    return ("ADD", items)


def _key(expr):
    """Conservative exact identities; never infer equivalence from sample rows.

    Apply linearity only to SUM. Nonlinear functions keep their structure;
    subtraction is represented by signed coefficients, preserving its direction.
    """
    if not expr.args:
        return ("VAR", expr.op)
    children = tuple(_key(arg) for arg in expr.args)
    if expr.op in ("+", "-"):
        return _add_terms(((children[0], 1), (children[1], 1 if expr.op == "+" else -1)))
    if expr.op == "SUM":
        child = children[0]
        if child[0] == "ZERO":
            return child
        if child[0] == "ADD":
            return _add_terms((("SUM", term), count) for term, count in child[1])
        return ("SUM", child)
    if expr.op == "*":
        factors = []
        for child in children:
            if child[0] == "MUL":
                factors.extend(child[1])
            else:
                factors.append(child)
        return ("MUL", tuple(sorted(factors)))
    if expr.op in ("MIN", "MAX"):
        children = tuple(sorted(children))
    return (expr.op, children)


def generate(report, adapter):
    result = receipt_inquiry.generate(report, adapter)
    if result['proposal']:
        proposal = receipt_inquiry.Proposal.model_validate(result['proposal'])
        trees = receipt_inquiry.compile_rules(contrast.event_body(report), proposal)
        if len({_key(tree) for tree in trees.values()}) != len(trees):
            raise EarningsError('生成的候選含交換、結合或求和拆分後等價的算式，請重新提出不同解釋。')
    return result
