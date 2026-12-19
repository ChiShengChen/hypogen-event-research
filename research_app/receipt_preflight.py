"""Diagnose unusable formulas before the first receipt without observing a payment."""

from typing import Annotated

from pydantic import Field

from . import contrast
from . import receipt_alternatives as extra
from . import receipt_inquiry as base
from .earnings import EarningsError
from .schema import Schema
from .settlement_math import _number


class Check(Schema):
    proposal: extra.Candidates
    batches: Annotated[list[base.Batch], Field(min_length=1, max_length=12)]


def inspect(report, body):
    p = body.proposal
    event = contrast.event_body(report)
    trees = base.compile_rules(event, p)
    # Check ticket identity, column set and cell syntax before blaming any formula.
    base.predictions({}, p, body.batches)
    invalid = {}
    for batch in body.batches:
        rows = [{k: _number(v) for k, v in row.items()} for row in batch.rows]
        for key, tree in trees.items():
            if key in invalid:
                continue
            y = base.math.evaluate(tree, rows)
            try:
                base.exact(y)
            except EarningsError:
                if y < 0:
                    reason = "總額為負，請確認是否允許反向付款"
                elif y >= 10**12:
                    reason = "總額超過十二位整數"
                else:
                    reason = "無法用六位以內小數精確表示"
                invalid[key] = {"ticket": batch.id, "reason": reason}
    kept = [r for k, r in zip(trees, p.rules, strict=True) if k not in invalid]
    proposal = None
    if invalid and len(kept) >= 2:
        candidate = p.model_copy(update={"rules": kept})
        try:
            base.compile_rules(event, candidate)
        except EarningsError:
            # Manual repair if an input column would be orphaned. Do not rotate
            # columns under an already pasted ledger.
            pass
        else:
            proposal = candidate.model_dump()
    return {"invalid": invalid, "proposal": proposal}
