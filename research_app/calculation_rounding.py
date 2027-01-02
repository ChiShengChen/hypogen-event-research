"""Classify legacy calculation rounding without changing stored report snapshots."""
from decimal import Decimal, InvalidOperation
from fractions import Fraction


def was_rounded(item):
    """Return True/False, or None when a legacy or malformed formula is unknown.

    `approximate` describes the input disclosures, not arithmetic rounding.
    Reconstruct only formulas emitted by disclosed_calculations. Values are
    converted from decimal strings to exact rationals before comparison.
    """
    try:
        left, right = item['operands']
        a, b, shown = (Decimal(left['value']), Decimal(right['value']), Decimal(item['value']))
        if not all(x.is_finite() for x in (a,b,shown)):
            return None
        first, second = f'{a:,f}', f'{b:,f}'
        difference = f'({first} − {second})'
        formula = item['formula']
        if formula == difference and item['unit'] == left['unit'] == right['unit']:
            exact = Fraction(a) - Fraction(b)
        elif item['unit'] == '%' and b:
            if formula == f'{first} ÷ {second} × 100%':
                exact = Fraction(a) * 100 / Fraction(b)
            elif formula == f'{difference} ÷ {second} × 100%':
                exact = (Fraction(a) - Fraction(b)) * 100 / Fraction(b)
            else:
                return None
        else:
            return None
        return Fraction(shown) != exact
    except (KeyError, TypeError, ValueError, InvalidOperation, ZeroDivisionError):
        return None
