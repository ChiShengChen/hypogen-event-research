"""Future-cohort entry point: present dates and amounts without positional ambiguity."""
import sys
from study import R, G, get, batch, create, grade

def label_periods(event):
    prior_day, current_day = event['prior_period'], event['period']
    if prior_day >= current_day:
        raise ValueError('Prior quarter must end before current quarter')
    prior, current = event['operating_income_usd']
    return {**event, 'operating_income_usd': {
        'prior_quarter': {'period_end': prior_day, 'usd': prior},
        'current_quarter': {'period_end': current_day, 'usd': current},
        'current_minus_prior_usd': current - prior,
    }}

if __name__ == '__main__':
    if sys.argv[1:] not in (['create'], ['grade']):
        raise SystemExit('Usage: python corrected_run.py create|grade')
    events = [label_periods(event) for event in get(R/'inputs/events.json')]
    if sys.argv[1] == 'create' and any(G.glob('Q*-draft.json')):
        raise SystemExit('Use a new run directory to keep locked outputs separate')
    marker = R/'inputs/labelled_period_version.txt'
    if sys.argv[1] == 'create':
        marker.write_text('chronology-v1\n')
    elif not marker.exists():
        raise SystemExit('Grade the matching chronology-v1 generation')
    batch(create if sys.argv[1]=='create' else grade, events)
