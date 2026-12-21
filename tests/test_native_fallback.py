from copy import deepcopy
import pytest
from research_app import native_fallback as nf


def card(question):
    return dict(question=question, mechanism="mechanism", rival="rival", expected="expected", alternative="alternative", check="public check")


def comparison():
    return nf.prepare({"event": "signed transaction", "as_of": "2025-01-01"}, card("native"), card("challenger"))


def vote(req, winner):
    return {"request_sha256": req["request_sha256"], "winner": winner}


def test_reversed_order_and_identity_private():
    x = comparison()
    a, b = x['requests']
    assert a['A'] == b['B'] and a['B'] == b['A']
    assert a['event_packet'] == b['event_packet']
    assert a['request_sha256'] != b['request_sha256']
    assert 'private' not in a and 'first_native' not in str(a)


def test_challenger_selected_only_with_two_consistent_votes():
    x = comparison()
    first = x['private']['first_native']
    votes = [vote(x['requests'][0], 'B' if first else 'A'), vote(x['requests'][1], 'A' if first else 'B')]
    out = nf.select(x, votes)
    assert out['selected_source'] == 'challenger' and out['selected'] == x['private']['challenger']
    assert not out['semantic_verified'] and out['additional_judge_calls_required'] == 2


def test_noisy_or_malformed_votes_preserve_native():
    x = comparison()
    first = x['private']['first_native']
    good = vote(x['requests'][0], 'B' if first else 'A')
    second = vote(x['requests'][1], 'A' if first else 'B')
    for votes in ([], [good], [good, vote(x['requests'][1], 'tie')],
                  [good, vote(x['requests'][1], 'B' if first else 'A')],
                  [good, {**second, 'request_sha256': good['request_sha256']}],
                  [good, {**second, 'winner': 'challenger'}], [good, {**second, 'extra': 1}]):
        out = nf.select(x, votes)
        assert out['selected_source'] == 'native' and out['selected'] == x['private']['native']


def test_corrupted_or_tampered_comparison_rejected():
    x = comparison()
    for f in ('event_packet', 'native', 'challenger'):
        changed = deepcopy(x)
        changed['private'][f]['injected'] = 'changed'
        with pytest.raises(ValueError): nf.select(changed, [])
    changed = deepcopy(x)
    changed['requests'][0]['A']['question'] = 'changed'
    with pytest.raises(ValueError): nf.select(changed, [])


def test_literal_fallback_is_defensively_copied():
    x = comparison()
    expected = deepcopy(x['private']['native'])
    result = nf.select(x, [])
    result['selected']['question'] = 'changed'
    assert x['private']['native'] == expected


def test_identical_cards_and_invalid_cards():
    x = nf.prepare({'event': 'x'}, card('same'), card('same'))
    assert nf.select(x, [])['reason'] == 'identical_cards'
    with pytest.raises(ValueError): nf.prepare({'event': 'x'}, card('ok'), {'question': 'missing fields'})
    with pytest.raises(ValueError): nf.prepare({}, card('ok'), card('ok'))


def test_absent_or_invalid_challenger_returns_native_immediately():
    native = card('native')
    for challenger in (None, {}, {'question': 'truncated'}):
        out = nf.start({'event': 'case'}, native, challenger)
        assert out['status'] == 'native_fallback' and out['selected'] == native
        assert out['reason'] == 'challenger_unavailable_or_invalid'
        assert out['semantic_verified'] is False
    assert nf.start({'event': 'case'}, native, card('challenger'))['status'] == 'ready'
    with pytest.raises(ValueError): nf.start({'event': 'case'}, {}, None)
