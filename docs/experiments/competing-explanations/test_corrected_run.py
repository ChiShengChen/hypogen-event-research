import unittest
from corrected_run import label_periods

class ChronologyTests(unittest.TestCase):
    def test_signed_amounts_stay_with_their_quarter(self):
        for old, new in [(12,-7),(-66,-50),(-7,12),(2,2)]:
            event=dict(prior_period='20230630',period='20240630',operating_income_usd=[old,new])
            x=label_periods(event)['operating_income_usd']
            self.assertEqual(x['prior_quarter'],dict(period_end='20230630',usd=old))
            self.assertEqual(x['current_quarter'],dict(period_end='20240630',usd=new))
            self.assertEqual(x['current_minus_prior_usd'],new-old)

    def test_reversed_dates_rejected(self):
        with self.assertRaises(ValueError):
            label_periods(dict(prior_period='20240630',period='20230630',operating_income_usd=[12,-7]))
