"""Duplicate calibration rows must not suppress later independent evidence."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from research_app import adaptive_calibration as cal

T = datetime(2024, 1, 1, tzinfo=timezone.utc)

class Store:
    def revision(self, rid, rev):
        return {'target': 'current', 'as_of': '2024-12-31T00:00:00+00:00'}

    @contextmanager
    def connection(self):
        yield self

    def execute(self, *args):
        return self

    def fetchone(self):
        return ('2024-12-31T00:00:00+00:00',)


def case(source, metric, day, outcome='support'):
    return cal._Case(issuer='alpha', source=source, metric=metric, route='direct',
                     asked=T+timedelta(days=day-1), settled=T+timedelta(days=day),
                     support=0.5, availability=0.9, outcome=outcome)


def test_discarded_duplicate_does_not_blacklist_its_other_metric(monkeypatch):
    # B duplicates A by source, but its distinct metric must not suppress C.
    cases = [case('source 1', ('alpha','period','m1'), 1),
             case('source 1', ('alpha','period','m2'), 2),
             case('source 2', ('alpha','period','m2'), 3, 'contradict')]
    monkeypatch.setattr(cal, '_history', lambda *args: iter(cases))
    result = cal.summary(Store(), 'current', 1)
    assert result['duplicates'] == 1
    assert result['n'] == result['availability_n'] == 2
    assert result['brier'] == 0.25


def test_retained_metrics_and_sources_still_block_duplicates(monkeypatch):
    cases = [case('source 1', ('alpha','period','m1'), 1),
             case('source 1', ('alpha','period','m2'), 2),
             case('source 2', ('alpha','period','m1'), 3)]
    monkeypatch.setattr(cal, '_history', lambda *args: iter(cases))
    result = cal.summary(Store(), 'current', 1)
    assert result['duplicates'] == 2
    assert result['n'] == 1
