"""Check newly generated receipt rules without changing sealed inquiry replay."""
from . import contrast, receipt_inquiry
from .earnings import EarningsError


def _key(expr):
    """Only commutative and associative identities with no domain assumptions."""
    if not expr.args:
        return expr.op, ()
    children = []
    for arg in expr.args:
        key = _key(arg)
        if expr.op in ('+', '*') and key[0] == expr.op:
            children.extend(key[1])
        else:
            children.append(key)
    if expr.op == 'SUM' and children[0][0] in ('+', '-'):
        op, terms = children[0]
        distributed = [('SUM', (term,)) for term in terms]
        if op == '+':
            distributed.sort()
        return op, tuple(distributed)
    if expr.op in ('+', '*', 'MIN', 'MAX'):
        children.sort()
    return expr.op, tuple(children)


def generate(report, adapter):
    result = receipt_inquiry.generate(report, adapter)
    if result['proposal']:
        proposal = receipt_inquiry.Proposal.model_validate(result['proposal'])
        trees = receipt_inquiry.compile_rules(contrast.event_body(report), proposal)
        if len({_key(tree) for tree in trees.values()}) != len(trees):
            raise EarningsError('生成的候選含交換、結合或求和拆分後等價的算式，請重新提出不同解釋。')
    return result
