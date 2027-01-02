"""Evidence numbers compare as exact rationals, never silently rounded."""
from decimal import Decimal
from fractions import Fraction
import pytest
from research_app.auto_questions import quantities, rejection


def check(source, candidate):
    data = {'evidence':[{'id':'E1','quote':source}], 'event_text':source,
            'finance':{'calculations':[]}}
    return rejection({'evidence_ids':['E1'], 'baseline':candidate}, data)


@pytest.mark.parametrize(('source','candidate'), [
    ('1/3%', '0.33%'), ('2/3%', '0.67%'), ('1/8%', '0.13%'),
    ('3/8%', '0.38%'), ('-1/3%', '-0.33%'), ('1/7%', '約0.14%'),
    ('0.33%', '1/3%'),
])
def test_fraction_and_rounded_decimal_do_not_match_exactly(source, candidate):
    assert check('比率為'+source, '比率為'+candidate)


@pytest.mark.parametrize(('source','candidate'), [
    ('1/2%', '0.5%'), ('1/4%', '0.25%'), ('1/8%', '0.125%'),
    ('2/4%', '0.5%'), ('-1/4%', '-0.25%'), ('0.125%', '1/8%'),
    ('1/3%', '2/6%'), ('3%', '3/1%'),
])
def test_exactly_equal_fraction_and_decimal_still_match(source, candidate):
    assert check('比率為'+source, '比率為'+candidate) is None


def test_exact_fraction_and_invalid_denominator():
    assert quantities('比率1/3%') == {(Fraction(1, 3), '%')}
    assert quantities('比率1/0%') == {(Decimal('1'), 'invalid fraction')}


def test_costco_exact_fraction_is_not_proven_by_rounded_calculation():
    # This production replay previously selected four cards. Its approximate
    # -7.69% finance calculation does not establish the exact -100/13%
    # threshold, so the corresponding card is now conservatively rejected.
    from research.adaptive_generation.v18.examples import replay
    auto = replay('costco')['auto_questions']
    assert len(auto['selected']) == 3
    rejected = [r for r in auto['rejected'] if '首輪續約率' in r['question']]
    assert len(rejected) == 1
    assert rejected[0]['reason'] == '金額或比例未能對應引文或試算'
