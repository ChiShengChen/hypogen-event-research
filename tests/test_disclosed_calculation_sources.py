"""A visible citation ID cannot launder unsupported calculation operands."""
import json
from pathlib import Path

from research_app.research import build_context
from research_app.schema import Event

EXAMPLE = Path('research_app/examples/asml-q3.json')


def context_with(**fields):
    raw = json.loads(EXAMPLE.read_text(encoding='utf-8'))
    raw['reported_calculations'][0]['value'].update(fields)
    return build_context(Event.model_validate(raw))


def test_valid_disclosed_operands_are_retained():
    result = context_with()
    assert 'asml-bookings-qoq' in {x['id'] for x in result['disclosed_calculations']}


def test_cited_paragraph_must_contain_the_operand_value():
    # This citation refers to real disclosed numbers, but not this number.
    result = context_with(value='1')
    assert 'asml-bookings-qoq' not in {x['id'] for x in result['disclosed_calculations']}
    assert 'asml-euv-share' in {x['id'] for x in result['disclosed_calculations']}


def test_value_in_different_paragraph_cannot_launder_wrong_citation():
    raw = json.loads(EXAMPLE.read_text(encoding='utf-8'))
    row = raw['reported_calculations'][0]
    # 1,400 is present in asml-q3:actual, but not the separately cited paragraph.
    row['value'].update(value='1400', evidence_id='high-na-order:order')
    result = build_context(Event.model_validate(raw))
    assert 'asml-bookings-qoq' not in {x['id'] for x in result['disclosed_calculations']}


def test_operand_must_preserve_its_sign():
    result = context_with(value='-2633')
    assert 'asml-bookings-qoq' not in {x['id'] for x in result['disclosed_calculations']}
