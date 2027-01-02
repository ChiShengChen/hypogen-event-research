"""Generated receipt candidates must not repeat exact algebraic identities."""
import pytest
from unittest.mock import patch
from research_app import mechanism_math as m, receipt_generation_v2 as gen, receipt_inquiry as inquiry
from research_app.earnings import EarningsError


def inputs():
    return {s: m.Input(symbol=s, label=s, unit='元', quote=s+s, kind='row') for s in 'ABC'}


@pytest.mark.parametrize(('left', 'right'), [
    ('SUM(A-(B+C))', 'SUM(A)-SUM(B)-SUM(C)'),
    ('SUM(A+(B-C))', 'SUM(B+A)-SUM(C)'),
    ('SUM((A-B)+(C-A))', 'SUM(C-B)'),
    ('SUM(A+A)', 'SUM(A)+SUM(A)'),
    ('SUM(MAX(A,B)+C)', 'SUM(C)+SUM(MAX(B,A))'),
])
def test_canonicalization_recognizes_nested_exact_identities(left, right):
    assert gen._key(m.parse(left, inputs())) == gen._key(m.parse(right, inputs()))


@pytest.mark.parametrize(('left', 'right'), [
    ('SUM(A-B)', 'SUM(B-A)'),
    ('SUM(MAX(A,B))', 'MAX(SUM(A),SUM(B))'),
    ('SUM(POS(A-B))', 'POS(SUM(A-B))'),
    ('SUM(A+B)', 'SUM(A)-SUM(B)'),
])
def test_canonicalization_does_not_assert_unsafe_equalities(left, right):
    assert gen._key(m.parse(left, inputs())) != gen._key(m.parse(right, inputs()))


def test_generation_rejects_nested_duplicate_candidates():
    proposal = inquiry.Proposal(
        target='結算金額', question='如何結算費用？', source='財務明細',
        fields=[{'symbol':s,'label':n,'unit':'元'} for s,n in zip('ABC',('甲費用','乙費用','丙費用'))],
        rules=[{'label':'方法一','formula':'SUM(A-(B+C))'},
               {'label':'方法二','formula':'SUM(A)-SUM(B)-SUM(C)'}])
    class Adapter:
        def _generate(self, schema, prompt, data):
            return {'proposal': proposal.model_dump(), 'gap': ''}
    with patch.object(inquiry.mechanism_discovery, 'context',
                      return_value={'event':'甲費用、乙費用、丙費用','issuer':'甲公司','period':'2025年'}):
        with pytest.raises(EarningsError, match='等價'):
            gen.generate({'event_text':'甲費用、乙費用、丙費用'}, Adapter())
