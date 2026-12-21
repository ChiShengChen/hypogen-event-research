"""Stored source approximation and arithmetic rounding are distinct."""
from types import SimpleNamespace
import pytest
from research_app import auto_finance
from research_app.research import disclosed_calculations
from research_app.schema import ReportedCalculation


def calculate(a, b, op='share', source_approx=False):
    value = dict(label='本期', value=a, unit='美元', evidence_id='E1', approximate=source_approx)
    baseline = dict(label='基期', value=b, unit='美元', evidence_id='E1')
    calc = ReportedCalculation(id='x', label='測試', operation=op, value=value, baseline=baseline)
    evidence = {'E1': {'id':'E1', 'quote':f'本期{a}美元，基期{b}美元。'}}
    result = disclosed_calculations(SimpleNamespace(reported_calculations=[calc]), evidence)
    assert len(result) == 1
    return result[0]


@pytest.mark.parametrize(('a','b','operation','source_approx','rounded','display'), [
    ('1','3','share',False, True,'約 33.33%'),
    ('1','2','share',False, False,'50.00%'),
    ('1','3','change',False, True,'約 -66.67%'),
    ('1','3','difference',False, False,'-2美元'),
    ('1','2','share',True, False,'約 50.00%'),
    ('1','3','share',True, True,'約 33.33%'),
])
def test_structured_finance_distinguishes_source_uncertainty_and_rounding(a,b,operation,source_approx,rounded,display):
    from research_app.calculation_rounding import was_rounded
    item=calculate(a,b,operation,source_approx)
    assert item['approximate'] is source_approx
    assert was_rounded(item) is rounded
    report={'disclosed_calculations':[item]}
    result=list(auto_finance._structured(report, {'E1'}))
    assert result[0][1] == display
    assert ('四捨五入' in result[0][3]) is rounded


@pytest.mark.parametrize(('a','b','operation','source_approx','relation','notes'), [
    ('1','3','share',False,'≈', ['計算結果四捨五入']),
    ('1','2','share',False,'=', []),
    ('1','3','difference',False,'=', []),
    ('1','2','share',True,'≈', ['來源金額為約數']),
    ('1','3','share',True,'≈', ['來源金額為約數','計算結果四捨五入']),
])
def test_checked_answer_distinguishes_approximate_sources_and_rounding(a,b,operation,source_approx,relation,notes):
    from research_app.schema import DetailedAnswer
    from research_app.store import Store
    item=calculate(a,b,operation,source_approx)
    class Adapter:
        def answer(self, report, question):
            return DetailedAnswer(answer='結果如下', evidence_ids=['E1'], gaps=[],
                                  coverage=[{'requirement':'結果', 'status':'answered'}], calculation_ids=['x'])
    report={'evidence':[{'id':'E1'}], 'disclosed_calculations':[item]}
    reply=Store.checked_answer(Adapter(),report,'比率？')['answer']
    assert f"{item['formula']} {relation} {item['value']}{item['unit']}" in reply
    assert ('來源金額為約數' in reply) is source_approx
    assert ('計算結果四捨五入' in reply) is ('計算結果四捨五入' in notes)


def test_malformed_legacy_formula_never_appears_exact():
    from research_app.calculation_rounding import was_rounded
    item=calculate('1','3')
    item['formula']='unknown legacy formula'
    assert was_rounded(item) is None
    output=list(auto_finance._structured({'disclosed_calculations':[item]}, {'E1'}))
    assert output[0][1] == '約 33.33%'
    assert '精確度未確認' in output[0][3]
