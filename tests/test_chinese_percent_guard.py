"""Chinese percent claims must be grounded as carefully as numeric percentages."""
from decimal import Decimal
import pytest
from research_app.auto_questions import quantities, rejection


def check(candidate, evidence='公司宣布產品上線。'):
    return rejection({'evidence_ids': [], 'baseline': candidate},
                     {'evidence': [], 'event_text': evidence, 'finance': {'calculations': []}})


@pytest.mark.parametrize('raw, value', [
    ('百分之百', '100'), ('百分之十', '10'), ('百分之五點五', '5.5'),
    ('負百分之五', '-5'), ('百分之負五', '-5'), ('百分之十二點二五', '12.25'),
    ('百分之5.5', '5.5'), ('百分之零', '0'), ('百分之一百零二', '102'),
])
def test_unquoted_claim_is_not_silently_accepted(raw, value):
    assert (Decimal(value), '%') in quantities('份額為' + raw)
    assert check('公司披露市場份額達' + raw)
    assert check('公司披露市場份額達' + raw, '公司披露市場份額達' + raw) is None
    assert check('公司披露市場份額達' + raw, f'公司披露市場份額達{value}%') is None


def test_sign_and_direction_match_disclosure_without_sign_laundering():
    assert check('報酬為負百分之五', '報酬為5%')
    assert check('報酬為負百分之五', '報酬為-5%') is None
    assert check('營收下降百分之五', '營收下降5%') is None
    assert check('營收下降百分之五', '營收上升5%')


def test_ranges_preserve_both_endpoints_and_decline_direction():
    assert quantities('年減百分之五至百分之十') == {(Decimal(-5), '%'), (Decimal(-10), '%')}
    assert check('收入年減百分之十', '收入年減百分之五至百分之十') is None
    assert check('收入年減百分之十', '收入年減百分之五至九')
    assert check('收入年減百分之十', '收入年減百分之五至十') is None
    assert check('收入年減百分之九', '收入年減百分之五至十')


def test_unsupported_numbers_are_not_accepted_as_partial_matches():
    for s in ('百分之一百二', '百分之十萬', '百分之一點十', '負百分之負五'):
        assert check('市場份額為' + s, '市場份額為' + s)


def test_zero_boundary_does_not_mask_a_separate_observed_zero():
    assert check('預期 >百分之零，市場份額為百分之零')
    assert check('營收高於百分之零')
    assert check('營收高於百分之零', '營收高於0%') is None
    data = {'evidence': [], 'event_text': '公司宣布事件。', 'finance': {'calculations': []}}
    assert rejection({'evidence_ids': [], 'expected': '>百分之零'}, data) is None
    assert rejection({'evidence_ids': [], 'expected': '>百分之零點五'}, data)
    assert rejection({'evidence_ids': [], 'expected': '>百分之零；實際營收高於百分之零'}, data)
    assert (Decimal(0), '%') in quantities('營收高於百分之零', exempt_zero_boundaries=False)
    assert quantities('營收高於百分之零', exempt_zero_boundaries=True) == set()


def test_ordinary_words_and_existing_english_percent():
    assert not quantities('本次報告百分比待查，其他資訊未公開。')
    assert quantities('growth 5%-10%') == {(Decimal(5), '%'), (Decimal(10), '%')}


def test_selected_evidence_not_other_evidence_is_used_for_chinese_claims():
    row = {'evidence_ids': ['E1'], 'baseline': '公司披露市佔率百分之百'}
    data = {'event_text': '新聞宣稱市佔率百分之百', 'finance': {'calculations': []},
            'evidence': [{'id': 'E1', 'quote': '公司披露市佔率50%'},
                         {'id': 'E2', 'quote': '公司披露市佔率100%'}]}
    assert rejection(row, data)
    row['evidence_ids'] = ['E2']
    assert rejection(row, data) is None

@pytest.mark.parametrize('text, expected', [('零%', '0'), ('零點五%', '0.5'), ('十%', '10'), ('負五%', '-5'), ('5%', '5'), ('十2%', None)])
def test_chinese_suffix_percent_is_not_an_unreported_fact(text, expected):
    if expected is None:
        assert check('成長' + text, '成長' + text)
        return
    assert check('成長' + text)
    assert check('成長' + text, '成長' + expected + '%') is None


def test_chinese_suffix_range_sign_direction_and_no_partial_parse():
    assert quantities('成長五%-十%') == {(Decimal(5), '%'), (Decimal(10), '%')}
    assert quantities('成長5%-十%') == {(Decimal(5), '%'), (Decimal(10), '%')}
    assert quantities('成長五%-10%') == {(Decimal(5), '%'), (Decimal(10), '%')}
    assert quantities('年減五%-十%') == {(Decimal(-5), '%'), (Decimal(-10), '%')}
    assert quantities('年減5%-十%') == {(Decimal(-5), '%'), (Decimal(-10), '%')}
    assert quantities('年減五%-10%') == {(Decimal(-5), '%'), (Decimal(-10), '%')}
    assert check('成長十%', '成長五%-10%') is None
    assert check('成長負十%', '成長五%-10%')


def test_chinese_currency_zero_and_sign_require_evidence():
    assert check('營收為零美元')
    assert check('營收為零美元', '營收為0美元') is None
    assert check('淨利為負五美元', '淨利為5美元')
    assert check('淨利為負五美元', '淨利為-5美元') is None
    assert check('營收為一百二美元', '營收為一百二美元')  # ambiguous
    assert check('營收為一百零二美元', '營收為102美元') is None


def test_suffix_zero_conditions_are_not_confused_with_factual_zero():
    data = {'evidence': [], 'event_text': '公司宣布事件。', 'finance': {'calculations': []}}
    for condition in ('>零%', '≥零美元', '<〇%'):
        assert rejection({'evidence_ids': [], 'expected': condition}, data) is None
        assert rejection({'evidence_ids': [], 'baseline': '銷售成長高於零%'}, data)
    assert rejection({'evidence_ids': [], 'expected': '>零點五%'}, data)
    assert rejection({'evidence_ids': [], 'expected': '>零%；實際成長零%'}, data)


def test_magnitude_unit_is_not_a_partial_numeral_or_a_free_fact():
    assert check('銷售金額是百萬美元')
    assert check('銷售金額是百萬美元', '銷售金額是百萬美元')
    assert quantities('單位為億歐元') == set()
    assert quantities('金額 2 百萬歐元') == {(Decimal(2), '百萬歐元')}


def test_symbolic_amount_unit_is_not_a_chinese_numeral():
    assert not any(unit == 'invalid chinese amount' for _, unit in quantities('基準毛利為 325×g 億歐元。'))
    assert not any(unit == 'invalid chinese amount' for _, unit in quantities('年營收改為 R 億歐元。'))


def test_arabic_million_unit_remains_available_as_evidence():
    assert (Decimal('74.67'), '百萬歐元') in quantities('+74.67百萬歐元', basis=True)


def test_trailing_metric_scale_is_unit_label_not_reported_amount():
    from research_app.auto_questions import rejection
    data = {'evidence': [], 'event_text': '公司發布公告。', 'finance': {'calculations': []}}
    assert rejection({'evidence_ids': [], 'metric': 'P+C，單位為百萬美元'}, data) is None
    assert rejection({'evidence_ids': [], 'metric': 'P+C，百萬美元'}, data) is None
    assert rejection({'evidence_ids': [], 'baseline': '公司實際收入百萬美元'}, data)


def test_comma_delimited_metric_unit_before_explanation():
    from research_app.auto_questions import rejection
    data = {'evidence': [], 'event_text': '公司發布公告。', 'finance': {'calculations': []}}
    assert rejection({'evidence_ids': [], 'metric': '兩期費用差，百萬美元，正值為節省'}, data) is None


def test_per_unit_sensitivity_is_conditional_not_observed_amount():
    from research_app.auto_questions import rejection
    data = {'evidence': [], 'event_text': '公司發布公告。', 'finance': {'calculations': []}}
    row = {'evidence_ids': [], 'mechanism': '每減少一美元支出，在收入與其餘費用不變下增加一美元部門營益。'}
    assert rejection(row, data) is None
    row['mechanism'] += ' 公司實際營收為一美元。'
    assert rejection(row, data)
