"""Check cohort completeness, recorded validation flags, judge records and usage receipts."""
import itertools, json
from pathlib import Path
from research_app.hypothesis_questions import PerspectiveBatch, validate_perspectives
from run import INPUT, MODELS, OUT

expected=set()
for event,model,arm in itertools.product(INPUT,MODELS,('direct','hypogen','dh','hd')):
    path=OUT/f'{event}-{model}-{arm}.json'
    expected.add(path)
    record=json.loads(path.read_text())
    assert record['calls'] and all(c['seconds']>0 and c['usage']['output_tokens']>0 for c in record['calls'])
    if arm in ('dh','hd'):
        assert record['ballot']['choice'] in ('left','right','tie') and record['ballot']['reason'].strip()
    else:
        batch=PerspectiveBatch.model_validate(record['bundle'])
        try:
            validate_perspectives(batch,INPUT[event])
            valid=True
        except ValueError:
            valid=False
        assert valid==record['valid']
assert set(OUT.glob('*.json'))==expected
print(f'Validated {len(expected)} case/model/arm records.')
