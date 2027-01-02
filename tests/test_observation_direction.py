from research_app.auto_questions import rejection
from research_app.observation_direction import observations


def check(source, candidate):
    return rejection({'evidence_ids': ['E1'], 'baseline': candidate}, {
        'evidence': [{'id': 'E1', 'quote': source}],
        'event_text': source, 'finance': {'calculations': []},
    })


def test_growth_decline_direction_must_match():
    assert check('營收衰退5%', '營收成長5%') == '數字方向與引文可能矛盾，請人工核對'
    assert check('營收成長5%', '營收衰退5%') == '數字方向與引文可能矛盾，請人工核對'
    assert check('營收衰退5%', '營收衰退5%') is None
    assert check('營收成長5%', '營收成長5%') is None


def test_profit_loss_are_not_interchangeable():
    assert check('公司虧損120萬元', '公司獲利120萬元') == '數字方向與引文可能矛盾，請人工核對'
    assert check('公司獲利120萬元', '公司虧損120萬元') == '數字方向與引文可能矛盾，請人工核對'
    assert check('公司虧損120萬元', '公司虧損120萬元') is None
    assert check('公司獲利120萬元', '公司獲利120萬元') is None


def test_other_sentence_or_metric_does_not_hide_conflict():
    assert check('營收衰退5%。另項指標成長5%', '營收成長5%')
    assert check('公司虧損120萬元。營收成長120萬元', '公司獲利120萬元')
    assert not observations('營收衰退。其餘項目成長5%')
    assert not observations('營收成長，其他資料是5%')


def test_source_period_or_conditional_is_not_forced_to_observation():
    assert not observations('假設營收成長5%')
    assert not observations('營收未成長5%')
    # Both opposite signs are visible: same amount may refer to distinct periods.
    assert check('營收衰退5%；營收成長5%', '營收成長5%') is None


def test_counterfactual_expected_outcomes_are_not_treated_as_observations():
    row = {'evidence_ids': ['E1'], 'baseline': '營收衰退5%',
           'expected': '營收成長5%'}
    data = {'evidence':[{'id':'E1', 'quote':'營收衰退5%'}],
            'event_text':'營收衰退5%', 'finance':{'calculations':[]}}
    assert rejection(row,data) is None


def test_named_entities_and_comma_scoped_conditions_are_not_conflated():
    assert not observations('甲公司營收衰退5%')
    assert not observations('甲公司虧損120萬元')
    assert not observations('若市場下滑，公司獲利120萬元')


def test_different_labeled_periods_are_not_assumed_to_conflict():
    from research_app.observation_direction import has_direction_conflict
    row = {"baseline": "公司營收成長5%（2024年）。"}
    assert not has_direction_conflict(row, ["公司營收衰退5%（2025年）。"])
    assert not has_direction_conflict({"baseline": "公司獲利120萬元（2024年）。"},
                                      ["公司虧損120萬元（2025年）。"])


def test_hypothesis_does_not_hide_explicit_fact_after_semicolon():
    assert check('營收衰退5%。', '假設成本不變；實際營收成長5%。') == '數字方向與引文可能矛盾，請人工核對'
    assert check('營收衰退5%。', '假設成本不變。實際營收成長5%。') == '數字方向與引文可能矛盾，請人工核對'
    assert check('公司虧損120萬元。', '假設成本不變；事實上公司獲利120萬元。') == '數字方向與引文可能矛盾，請人工核對'


def test_conditional_scope_remains_after_comma_or_ambiguous_semicolon():
    assert not observations('假設營收成長5%，成本不變')
    assert not observations('假設成本不變，營收成長5%')
    assert not observations('假設成本不變；營收成長5%')
    assert not observations('假設成本不變，實際營收成長5%')
    assert check('營收衰退5%', '假設營收成長5%，成本不變') is None


def test_decimals_and_next_sentence_are_separated():
    assert check('營收衰退5.2%', '假設成本不變。實際營收成長5.2%。') == '數字方向與引文可能矛盾，請人工核對'
    assert check('營收衰退5%', '若成本不變，營收成長5%。') is None
